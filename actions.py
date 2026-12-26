"""Local action plans and append-only review history."""
import csv
import hashlib
import io
import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field

from insights import classify
from demo_mode import enabled as demo_enabled, workspace
from providers import fallback, generate, provider
from usage import usage

DB = Path(__file__).with_name(".adpilot.sqlite3")
router = APIRouter(prefix="/api/v1/actions")
SCHEMA = """
CREATE TABLE IF NOT EXISTS reports(
 id INTEGER PRIMARY KEY, fingerprint TEXT UNIQUE, title TEXT, kind TEXT,
 cutoff TEXT, target TEXT, lag INTEGER, created TEXT DEFAULT CURRENT_TIMESTAMP,
 snapshot TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS tasks(
 id INTEGER PRIMARY KEY, report INTEGER REFERENCES reports(id) ON DELETE CASCADE,
 details TEXT, instruction TEXT, status TEXT DEFAULT 'pending', version INTEGER DEFAULT 0,
 advice TEXT, outcome TEXT);
CREATE INDEX IF NOT EXISTS task_report ON tasks(report);
CREATE TABLE IF NOT EXISTS events(
 id INTEGER PRIMARY KEY, task INTEGER REFERENCES tasks(id) ON DELETE CASCADE,
 event TEXT, note TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS event_task ON events(task);
CREATE TABLE IF NOT EXISTS experiments(
 report INTEGER PRIMARY KEY REFERENCES reports(id) ON DELETE CASCADE,
 scenario TEXT NOT NULL, followup TEXT);
"""
FIELDS = "id,title,kind,cutoff,target,lag,created"


@contextmanager
def connect(write=False):
    path = workspace.get() if demo_enabled() else DB
    if path is None:
        raise HTTPException(403, "Open the dashboard to start a demo workspace.")
    with closing(sqlite3.connect(path)) as db, db:
        if demo_enabled():
            db.execute("PRAGMA max_page_count=512")
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript(SCHEMA)
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield db


def recommendations(kind, snapshot, target):
    if kind == "terms":
        for t in snapshot["terms"]:
            if t["action"] == "Review intent":
                yield dict(campaign=t["campaign"], term=t["search_term"], priority="High",
                           title="Review negative keyword", spend=t["mature"], clicks=t["clicks"],
                           conversions=t["sales"], risk="An exclusion can block relevant searches.",
                           instruction="Check intent and tracking. If irrelevant, test an exact-match negative for this query.")
        return
    for row in snapshot["campaigns"]:
        signal, instruction = classify(row, target)
        cost, sales = row["cost_inr"], row["conversions"]
        if not cost:
            continue
        titles = {"above_target": "Reduce acquisition cost", "no_conversions": "Verify tracking",
                  "growth_test": "Test more reach", "monitor": "Collect evidence", "on_target": "Monitor CPA"}
        priority = "High" if signal == "no_conversions" or (
            signal == "above_target" and cost >= 2 * target * sales) else (
            "Medium" if signal in ("above_target", "growth_test") else "Low")
        yield dict(campaign=row["campaign"], priority=priority, title=titles[signal], spend=cost,
                   clicks=row["clicks"], conversions=sales, cpa=row["cpa_inr"], roas=row["roas"],
                   risk="Check margins and conversion value before changing bids.", instruction=instruction)
    days = snapshot["daily"]
    if len(days) >= 8:
        last = days[-1]["day"]
        if (last - days[-8]["day"]).days == 7:
            mean = sum(d["cost_inr"] for d in days[-8:-1]) / 7
            if mean and days[-1]["cost_inr"] * 2 >= 3 * mean:
                yield dict(campaign="All campaigns", title="Investigate spend spike", priority="High",
                           spend=days[-1]["cost_inr"], average=mean, day=last.isoformat(),
                           instruction="Compare the latest mature day with the prior week. Check budget edits and traffic sources.",
                           risk="Promotions or weekday patterns can explain a spike.")


def save(kind, raw, title, cutoff, target, lag, snapshot, experiment=None):
    config = [kind, str(cutoff), str(target.normalize()), lag]
    identity = config if experiment is None else [*config, "experiment", experiment]
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True).encode() + raw).hexdigest()
    with connect(True) as db:
        existing = db.execute("SELECT id FROM reports WHERE fingerprint=?", (digest,)).fetchone()
        if existing:
            return {"id": existing["id"]}
        report_id = db.execute(
            "INSERT INTO reports(fingerprint,title,kind,cutoff,target,lag,snapshot) VALUES(?,?,?,?,?,?,?)",
            (digest, title[:140], *config[:2], str(target), lag, json.dumps(snapshot, default=str))).lastrowid
        if experiment is not None:
            db.execute("INSERT INTO experiments(report,scenario) VALUES(?,?)",
                       (report_id, json.dumps(experiment)))
            tasks = [dict(
                campaign="Scenario campaigns", title="Test budget allocation", priority="Medium",
                spend=snapshot["totals"]["cost_inr"], clicks=snapshot["totals"]["clicks"],
                conversions=snapshot["totals"]["conversions"],
                instruction=f"Apply the saved allocation as a controlled {experiment['baseline_days']}-day test "
                            "after the report cutoff. Keep other settings stable. After the conversion lag, "
                            f"stop or revise the test if CPA exceeds INR {target} at comparable spend.",
                risk="Agree on a stop condition before making changes, and review results after the conversion lag.",
            )]
        else:
            tasks = recommendations(kind, snapshot, target)
        for task in tasks:
            instruction = task.pop("instruction")
            task_id = db.execute("INSERT INTO tasks(report,details,instruction) VALUES(?,?,?)",
                                 (report_id, json.dumps(task, default=str), instruction)).lastrowid
            db.execute("INSERT INTO events(task,event,note) VALUES(?,?,?)", (task_id, "created", instruction))
        return {"id": report_id}


@router.get("")
def plans():
    with connect() as db:
        return [dict(r) for r in db.execute(f"SELECT {FIELDS} FROM reports ORDER BY id DESC")]


@router.get("/{report_id}")
def read(report_id: int):
    return load_plan(report_id)[0]


def load_plan(report_id: int):
    with connect() as db:
        report = db.execute(f"SELECT {FIELDS},snapshot FROM reports WHERE id=?", (report_id,)).fetchone()
        if not report:
            raise HTTPException(404, "Plan not found")
        tasks = []
        for row in db.execute("SELECT * FROM tasks WHERE report=?", (report_id,)):
            task = dict(row)
            task.update(json.loads(task.pop("details")))
            for field in ("advice", "outcome"):
                task[field] = json.loads(task[field]) if task[field] else None
            task["history"] = []
            tasks.append(task)
        by_id = {t["id"]: t for t in tasks}
        for event in db.execute("SELECT e.* FROM events e JOIN tasks t ON e.task=t.id "
                                "WHERE t.report=? ORDER BY e.id DESC", (report_id,)):
            by_id[event["task"]]["history"].append(dict(event))
        tasks.sort(key=lambda t: (["High", "Medium", "Low"].index(t["priority"]), -Decimal(t["spend"])))
        result = dict(report, tasks=tasks)
        experiment = db.execute("SELECT scenario,followup FROM experiments WHERE report=?",
                                (report_id,)).fetchone()
        if experiment:
            result["experiment"] = json.loads(experiment["scenario"])
            result["experiment"]["followup"] = json.loads(experiment["followup"]) if experiment["followup"] else None
        data = json.loads(result.pop("snapshot"))
        if report["kind"] == "campaigns":
            total = Decimal(data["totals"]["cost_inr"])
            healthy = sum(Decimal(r["cost_inr"]) for r in data["campaigns"]
                          if Decimal(r["cost_inr"]) <= Decimal(report["target"]) * Decimal(r["conversions"]))
            result["health"] = round(100 * healthy / total) if total else None
        else:
            result["review_inr"] = data["review_inr"]
        return result, data


@router.get("/{report_id}/snapshot")
def snapshot(report_id: int):
    with connect() as db:
        row = db.execute("SELECT snapshot FROM reports WHERE id=?", (report_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Plan not found")
        return Response(row["snapshot"], media_type="application/json", headers={"Cache-Control": "no-store"})


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    version: int = Field(ge=0)
    event: Literal["edit", "approve", "reject", "reopen", "implement", "measure", "review"]
    note: str = Field(default="", max_length=1000)
    spend: Decimal | None = Field(default=None, ge=0, le=10**12, decimal_places=2)
    conversions: Decimal | None = Field(default=None, ge=0, le=10**9, decimal_places=4)
    through: date | None = None


class Guidance(BaseModel):
    rationale: str = Field(min_length=1, max_length=600)
    experiment: str = Field(min_length=1, max_length=450)
    stop_condition: str = Field(min_length=1, max_length=450)


TRANSITIONS = {
    "pending": {"approve": "approved", "reject": "rejected", "edit": "pending"},
    "approved": {"reopen": "pending", "implement": "implemented"},
    "rejected": {"reopen": "pending"},
    "implemented": {"measure": "measured"},
    "measured": {"measure": "measured"},
}


def lookup(db, task_id, version):
    row = db.execute("SELECT t.*,r.cutoff,r.target,r.lag FROM tasks t JOIN reports r "
                     "ON t.report=r.id WHERE t.id=?", (task_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Action not found")
    if row["version"] != version:
        raise HTTPException(409, "This action changed. Reload the plan.")
    return row


def review(row):
    if fallback():
        raise HTTPException(503, "AI is not configured. Local guidance remains available.")
    fields = json.loads(row["details"])
    evidence = {k: v for k, v in fields.items() if k not in ("campaign", "term")}
    evidence.update(target=row["target"], lag=row["lag"])
    try:
        usage(reserve=True)
        advice = generate(
            instructions="Review this advertising action using mature INR data. Give a concise rationale, "
            "a reversible test and a stop condition. Do not invent context, guarantee outcomes or "
            "assume the query is irrelevant. One sentence per field. No account changes.",
            payload=json.dumps(evidence), schema=Guidance, tokens=1700)
        return json.dumps(dict(provider=provider(), **advice.model_dump()))
    except OverflowError:
        raise HTTPException(429, "Daily Copilot limit reached. Local guidance remains available.")
    except (ValueError, sqlite3.Error):
        raise HTTPException(503, "AI unavailable. Local guidance remains available.")


@router.patch("/tasks/{task_id}")
def update(task_id: int, change: Change):
    event, note = change.event, change.note
    if event == "review":
        with connect() as db:
            existing = lookup(db, task_id, change.version)
            if existing["status"] != "pending":
                raise HTTPException(409, "Only pending actions can request review.")
        advice = review(existing)
    with connect(True) as db:
        row = lookup(db, task_id, change.version)
        if event == "measure" and db.execute("SELECT 1 FROM experiments WHERE report=?",
                                             (row["report"],)).fetchone():
            raise HTTPException(422, "Upload a campaign follow-up for this experiment.")
        status = row["status"]
        instruction, outcome = row["instruction"], row["outcome"]
        if event == "review":
            note = "AI review from " + provider()
        else:
            advice = row["advice"]
            status = TRANSITIONS[status].get(event)
            if not status:
                raise HTTPException(409, "Invalid action transition")
        if event == "edit":
            if not note:
                raise HTTPException(422, "Enter an implementation plan")
            instruction = note
        if event == "measure":
            if (change.spend is None or change.conversions is None or not change.through
                    or change.through <= date.fromisoformat(row["cutoff"])):
                raise HTTPException(422, "Enter spend, conversions and a date after the report cutoff.")
            outcome = json.dumps(dict(spend=str(change.spend), conversions=str(change.conversions),
                                      through=str(change.through)))
            note = f"{change.through} · INR {change.spend} · {change.conversions} conversions. {note}"
        db.execute("UPDATE tasks SET status=?,instruction=?,outcome=?,advice=?,version=version+1 WHERE id=?",
                   (status, instruction, outcome, advice, task_id))
        db.execute("INSERT INTO events(task,event,note) VALUES(?,?,?)", (task_id, event, note))
        return {"status": status}


def record_experiment(report_id, version, result):
    with connect(True) as db:
        row = db.execute("SELECT t.id,t.status,t.version FROM tasks t JOIN experiments e "
                         "ON e.report=t.report WHERE e.report=?", (report_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Experiment not found")
        if row["version"] != version or row["status"] not in ("implemented", "measured"):
            raise HTTPException(409, "Reload the experiment and mark it implemented before uploading results.")
        db.execute("UPDATE experiments SET followup=? WHERE report=?",
                   (json.dumps(result, default=str), report_id))
        db.execute("UPDATE tasks SET status='measured',version=version+1 WHERE id=?", (row["id"],))
        note = f"{result['start']} to {result['end']} · {result['source']}. {result['note']}"
        db.execute("INSERT INTO events(task,event,note) VALUES(?,?,?)", (row["id"], "measure", note))
        return {"status": "measured"}


def decide_experiment(report_id, version, decision, note):
    with connect(True) as db:
        row = db.execute("SELECT t.id,t.version,e.followup FROM tasks t JOIN experiments e "
                         "ON e.report=t.report WHERE e.report=?", (report_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Experiment not found")
        if not row["followup"] or row["version"] != version:
            raise HTTPException(409, "Reload the experiment and verify the follow-up before deciding.")
        result = json.loads(row["followup"])
        result["decision"] = decision
        result["decision_note"] = note
        db.execute("UPDATE experiments SET followup=? WHERE report=?", (json.dumps(result), report_id))
        db.execute("UPDATE tasks SET version=version+1 WHERE id=?", (row["id"],))
        db.execute("INSERT INTO events(task,event,note) VALUES(?,?,?)",
                   (row["id"], "decision", f"{decision.capitalize()}. {note}"))
        return {"decision": decision}


@router.get("/{report_id}/export")
def export(report_id: int):
    plan = read(report_id)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Campaign", "Search term", "Priority", "Status", "Action", "Spend INR", "Cutoff"])
    for task in plan["tasks"]:
        if task["status"] in ("approved", "implemented", "measured"):
            fields = [task["campaign"], task.get("term", ""), task["priority"], task["status"],
                      task["instruction"], task["spend"], plan["cutoff"]]
            writer.writerow(["'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v for v in fields])
    return Response(out.getvalue().encode("utf-8-sig"), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="adpilot-plan-{report_id}.csv"'})


@router.delete("/{report_id}")
def delete(report_id: int):
    with connect(True) as db:
        if not db.execute("DELETE FROM reports WHERE id=?", (report_id,)).rowcount:
            raise HTTPException(404, "Plan not found")
    return {"deleted": True}
