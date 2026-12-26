import csv
import io
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Literal

import actions
import demo_mode
import experiments
import google_ads
import reports

from fastapi import FastAPI, Form, HTTPException, Query, UploadFile
from pydantic import ValidationError
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from audit import audit
from campaigns import performance
from insights import recommend
from budget_review import explain, Scenario
from copilot import interpret, Question
from providers import provider
from agent import Findings, Turn, run_agent, usage

app = FastAPI(title="AdPilot")
app.add_middleware(demo_mode.DemoIsolation)
app.include_router(actions.router)
app.include_router(google_ads.router)


@app.get("/api/v1/provider")
def active_provider():
    return {"provider": provider(), "public_demo": True} if demo_mode.enabled() else {"provider": provider()}


@app.post("/api/v1/copilot")
def copilot(query: Question):
    """Opt-in question interpretation. No CSV or conversation transcript required."""
    return interpret(query)


@app.get("/api/v1/copilot/usage")
def copilot_usage():
    return usage()


@app.post("/api/v1/copilot/plan")
def plan(turn: Turn):
    return run_agent(turn)


@app.post("/api/v1/copilot/answer")
def answer(turn: Findings):
    return run_agent(turn)


@app.post("/api/v1/campaigns/budget-review")
def budget_review(scenario: Scenario):
    """Optional AI commentary on anonymous scenario inputs."""
    return explain(scenario)


LIMIT = 2_000_000
ROOT = Path(__file__).resolve().parent
PUBLIC_SAMPLES = ("demo_public_campaigns.csv", "demo.csv", "demo_experiment_followup.csv")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/samples/{kind}")
def sample_csv(kind: str):
    samples = {"terms": "demo.csv", "campaigns": "campaign_demo.csv"}
    if demo_mode.enabled():
        samples.update(campaigns=PUBLIC_SAMPLES[0], followup=PUBLIC_SAMPLES[2])
    if kind not in samples:
        raise HTTPException(404)
    return FileResponse(ROOT / samples[kind], filename=samples[kind])


def parse_csv(raw, required, aggregate, *args):
    try:
        rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
        headers = rows.fieldnames or []
        if not required.issubset(headers) or len(set(headers)) != len(headers):
            raise ValueError("Invalid headers")
        return aggregate(rows, *args)
    except (ValueError, csv.Error, ArithmeticError) as exc:
        raise HTTPException(422, "Check CSV encoding, headers and numeric values" if not
                            str(exc).startswith("Invalid input on row") else str(exc)) from exc


def report(raw, as_of, target, lag):
    required = {"day", "campaign", "search_term", "clicks", "impressions", "cost_inr", "conversions"}
    groups = parse_csv(raw, required, audit, as_of, target, lag)
    return {
        "reported_inr": sum(g["cost"] for g in groups.values()),
        "review_inr": sum(g["mature"] for g in groups.values() if g["action"] == "Review intent"),
        "terms": [dict(campaign=c, search_term=t, **g) for (c, t), g in groups.items()],
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/v1/demo")
def demo():
    return report(Path(__file__).with_name("demo.csv").read_bytes(),
                  date(2026, 12, 19), Decimal(300), 7)


@app.post("/api/v1/analyze")
def analyze(file: UploadFile, as_of: date,
            target: Decimal = Query(Decimal(300), gt=0, le=100000000),
            lag: int = Query(7, ge=0, le=365)):
    return report(read_upload(file), as_of, target, lag)


def read_upload(file):
    raw = file.file.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise HTTPException(413, "CSV exceeds 2 MB")
    if demo_mode.enabled():
        def normalized(data):
            return data.replace(b"\r\n", b"\n").removeprefix(b"\xef\xbb\xbf").strip()
        if not any(normalized(raw) == normalized((ROOT / sample).read_bytes()) for sample in PUBLIC_SAMPLES):
            raise HTTPException(422, "The public demo accepts only the included synthetic reports.")
    return raw


CAMPAIGN_FIELDS = {"day", "campaign", "impressions", "clicks", "cost_inr",
                   "conversions", "conversion_value_inr"}


@app.post("/api/v1/reports/performance")
def performance_pdf(file: UploadFile, kind: Literal["campaigns", "terms"], as_of: date,
                    target: Decimal = Query(Decimal(300), gt=0, le=100000000),
                    lag: int = Query(7, ge=0, le=365)):
    raw = read_upload(file)
    if kind == "campaigns":
        data = parse_csv(raw, CAMPAIGN_FIELDS, performance, as_of)
        mature = parse_csv(raw, CAMPAIGN_FIELDS, performance, as_of, lag)
    else:
        data, mature = report(raw, as_of, target, lag), None
    pdf = reports.render(kind, data, file.filename or kind, as_of, lag, target, mature=mature)
    return reports.download(kind, as_of, pdf)


@app.get("/api/v1/reports/plans/{report_id}")
def plan_pdf(report_id: int):
    plan, data = actions.load_plan(report_id)
    return reports.download(f"plan-{report_id}", plan["cutoff"], reports.saved(plan, data))


@app.post("/api/v1/reports/budget")
def scenario_pdf(plan: reports.Simulation):
    pdf = reports.render("budget", plan, plan.source, plan.cutoff, plan.lag, plan.target)
    return reports.download("budget", plan.cutoff, pdf)


@app.post("/api/v1/actions")
def create_plan(file: UploadFile, kind: Literal["campaigns", "terms"], as_of: date,
                target: Decimal = Query(Decimal(300), gt=0, le=100000000, decimal_places=2),
                lag: int = Query(7, ge=0, le=365)):
    raw = read_upload(file)
    if kind == "campaigns":
        snapshot = parse_csv(raw, CAMPAIGN_FIELDS, performance, as_of, lag)
    else:
        snapshot = report(raw, as_of, target, lag)
    return actions.save(kind, raw, file.filename or kind, as_of, target, lag, snapshot)


@app.post("/api/v1/experiments")
def save_experiment(file: UploadFile, scenario: str = Form(..., max_length=2_000_000)):
    try:
        plan = reports.Simulation.model_validate_json(scenario)
    except ValidationError as error:
        raise HTTPException(422, "Choose a valid, balanced Budget Lab scenario.") from error
    target = Decimal(str(plan.target))
    if not Decimal(0) < target <= 100_000_000:
        raise HTTPException(422, "Enter a valid target CPA.")
    raw = read_upload(file)
    snapshot = parse_csv(raw, CAMPAIGN_FIELDS, performance, plan.cutoff, plan.lag)
    frozen = experiments.freeze(plan, snapshot)
    title = "Budget experiment · " + (file.filename or "Campaign report")
    return actions.save("campaigns", raw, title, plan.cutoff, target, plan.lag, snapshot, frozen)


@app.post("/api/v1/experiments/{report_id}/followup")
def follow_up(report_id: int, file: UploadFile, details: str = Form(..., max_length=4000)):
    try:
        follow = experiments.FollowUp.model_validate_json(details)
    except ValidationError as error:
        raise HTTPException(422, "Enter valid follow-up dates and a decision.") from error
    plan = actions.read(report_id)
    if "experiment" not in plan:
        raise HTTPException(404, "Experiment not found")
    if not date.fromisoformat(plan["cutoff"]) < follow.start <= follow.end <= follow.cutoff:
        raise HTTPException(422, "Use a follow-up window after the saved report cutoff.")
    if (follow.cutoff - follow.end).days < plan["lag"]:
        raise HTTPException(422, "Wait for the saved conversion lag after the follow-up end date.")

    def window(rows):
        snapshot = performance(rows, date.max)
        if snapshot["daily"][0]["day"] < follow.start or snapshot["daily"][-1]["day"] > follow.end:
            raise HTTPException(422, "Every CSV row must be inside the follow-up window.")
        return snapshot

    snapshot = parse_csv(read_upload(file), CAMPAIGN_FIELDS, window)
    result = experiments.compare(plan["experiment"], follow, snapshot, (file.filename or "Follow-up")[:140])
    return actions.record_experiment(report_id, follow.version, result)


@app.patch("/api/v1/experiments/{report_id}/decision")
def experiment_decision(report_id: int, change: experiments.ExperimentDecision):
    return actions.decide_experiment(report_id, change.version, change.decision, change.note)


@app.get("/api/v1/campaigns/demo")
def campaign_demo():
    raw = Path(__file__).with_name("campaign_demo.csv").read_bytes()
    return parse_csv(raw, CAMPAIGN_FIELDS, performance, date(2026, 12, 19))


@app.post("/api/v1/campaigns")
def campaigns(file: UploadFile, as_of: date):
    """Upload daily campaign totals with conversion value in INR."""
    return parse_csv(read_upload(file), CAMPAIGN_FIELDS, performance, as_of)


@app.post("/api/v1/campaigns/insights")
def campaign_insights(file: UploadFile, as_of: date,
                      target: Decimal = Query(Decimal(300), gt=0, le=100000000, decimal_places=2),
                      lag: int = Query(7, ge=0, le=365), use_ai: bool = False):
    """Review mature campaigns. Opt in to send unnamed aggregate metrics to OpenAI."""
    report = parse_csv(read_upload(file), CAMPAIGN_FIELDS, performance, as_of, lag)
    return recommend(report["campaigns"], target, lag, use_ai)
