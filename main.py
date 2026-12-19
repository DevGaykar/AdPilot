import csv
import io
from datetime import date
from decimal import Decimal
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, UploadFile

from audit import audit

app = FastAPI(title="AdPilot")
LIMIT = 2_000_000


def report(raw, as_of, target, lag):
    try:
        rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
        headers = rows.fieldnames or []
        required = {"day", "campaign", "search_term", "clicks", "impressions", "cost_inr", "conversions"}
        if not required.issubset(headers) or len(set(headers)) != len(headers):
            raise ValueError("Check column names against demo.csv")
        groups = audit(rows, as_of, target, lag)
    except (ValueError, csv.Error, ArithmeticError) as exc:
        raise HTTPException(422, "Check CSV encoding, headers and numeric values" if not
                            str(exc).startswith("Invalid input on row") else str(exc)) from exc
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
    raw = file.file.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise HTTPException(413, "CSV exceeds 2 MB")
    return report(raw, as_of, target, lag)
