"""Optional narrative for a client-side simulation. Never changes allocations."""
from typing import Annotated, Literal

from providers import fallback, generate
from pydantic import BaseModel, Field, FiniteFloat

Metric = Annotated[FiniteFloat, Field(ge=0)]


class Change(BaseModel):
    index: int = Field(ge=1, le=500)
    baseline: int = Field(ge=0, le=10**10)
    proposed: int = Field(ge=0, le=10**10)
    conversions: Metric
    spend: Metric
    revenue: Metric


class Scenario(BaseModel):
    goal: Literal["conversions", "cpa", "roas"]
    cap_percent: Literal[10, 25, 40]
    changes: list[Change] = Field(min_length=1, max_length=5)


class Explanation(BaseModel):
    rationale: str
    risk: str
    experiment: str


def explain(scenario):
    if reason := fallback():
        return {"status": reason}
    try:
        result = generate(
            instructions=(
                "Review the largest changes in a hypothetical INR campaign plan. "
                "Spend, revenue and conversions are historical mature totals. "
                "Baseline and proposed are scenario budgets. The simulator assumes "
                "outcomes scale with the square root of spend. Other rows may be omitted. "
                "Refer to campaigns by #index. Explain the tradeoff for the goal, one "
                "risk and a controlled test with a stop condition. One short sentence "
                "per field. No guarantees, new allocations or claims of causality."),
            payload=scenario.model_dump_json(), schema=Explanation, tokens=1800)
        return {"status": "completed", "review": result}
    except ValueError:
        return {"status": "unavailable"}
