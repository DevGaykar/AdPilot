"""Optional narrative for a client-side simulation. Never changes allocations."""
import os
from typing import Annotated, Literal

from openai import OpenAI, OpenAIError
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
    if not os.getenv("OPENAI_API_KEY"):
        return {"status": "missing_key"}
    try:
        with OpenAI(timeout=25, max_retries=0) as client:
            response = client.responses.parse(
                model=os.getenv("OPENAI_MODEL", "gpt-6.3-astra"), store=False,
                instructions=(
                    "Review the largest changes in a hypothetical INR campaign plan. "
                    "Spend, revenue and conversions are historical mature totals. "
                    "Baseline and proposed are scenario budgets. The simulator assumes "
                    "outcomes scale with the square root of spend. Other rows may be omitted. "
                    "Refer to campaigns by #index. Explain the tradeoff for the goal, one "
                    "risk and a controlled test with a stop condition. One short sentence "
                    "per field. No guarantees, new allocations or claims of causality."),
                input=scenario.model_dump_json(), text_format=Explanation, max_output_tokens=1800)
        if response.status == "completed" and response.output_parsed:
            return {"status": "completed", "review": response.output_parsed}
    except (OpenAIError, ValueError):
        pass
    return {"status": "unavailable"}
