import csv
import io
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Literal

import actions
import google_ads
import reports

from fastapi import FastAPI, HTTPException, Query, UploadFile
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
app.include_router(actions.router)
app.include_router(google_ads.router)


@app.get("/api/v1/provider")
def active_provider():
    return {"provider": provider()}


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
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/samples/{kind}")
def sample_csv(kind: str):
    samples = {"terms": "demo.csv", "campaigns": "campaign_demo.csv"}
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
