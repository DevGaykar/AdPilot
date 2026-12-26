"""Validate a Budget Lab snapshot and compare it with a mature follow-up."""
from datetime import date
from decimal import Decimal
from math import floor, sqrt
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field

from campaigns import metrics
from reports import Simulation

Decision = Literal["continue", "adjust", "stop"]


class FollowUp(BaseModel):
    start: date
    end: date
    cutoff: date
    version: int = Field(ge=0)
    note: str = Field(max_length=1000)


class ExperimentDecision(BaseModel):
    version: int = Field(ge=0)
    decision: Decision
    note: str = Field(max_length=1000)


def freeze(scenario: Simulation, snapshot):
    campaigns = snapshot["campaigns"]
    names = [row["campaign"] for row in campaigns]
    allocations = {row.campaign: row for row in scenario.rows}
    if len(names) != len(scenario.rows) or len(allocations) != len(names) or set(names) != allocations.keys():
        raise HTTPException(422, "The scenario must include every mature campaign once.")
    budget = sum(row.baseline for row in scenario.rows)
    total = sum(float(row["cost_inr"]) for row in campaigns)
    if not total:
        raise HTTPException(422, "The scenario needs positive mature spend.")
    exact = [budget * float(row["cost_inr"]) / total for row in campaigns]
    baseline = [floor(value) for value in exact]
    order = sorted(range(len(names)), key=lambda i: -(exact[i] - baseline[i]))
    for i in order[:budget - sum(baseline)]:
        baseline[i] += 1
    for row, share in zip(campaigns, baseline):
        selected = allocations[row["campaign"]]
        value = row["conversion_value_inr"] if scenario.goal == "roas" else row["conversions"]
        eligible = row["clicks"] >= 20 and row["conversions"] >= 3 and row["cost_inr"] > 0 and value > 0
        if selected.baseline != share or (not eligible and selected.proposed != share):
            raise HTTPException(422, "The allocation does not match the report or its eligibility limits.")

    def project(field):
        conversions = revenue = 0.0
        for row in campaigns:
            spend = row["cost_inr"]
            factor = sqrt(getattr(allocations[row["campaign"]], field) / float(spend)) if spend else 0
            conversions += factor * float(row["conversions"])
            revenue += factor * float(row["conversion_value_inr"])
        return [conversions, budget / conversions if conversions else None, revenue / budget]

    days = snapshot["daily"]
    return dict(goal=scenario.goal, limit=scenario.limit, budget=budget,
                rows=[allocations[name].model_dump() for name in names],
                before=project("baseline"), after=project("proposed"),
                baseline_start=days[0]["day"].isoformat(), baseline_end=days[-1]["day"].isoformat(),
                baseline_days=(days[-1]["day"] - days[0]["day"]).days + 1)


def compare(scenario, follow, snapshot, source):
    planned = {row["campaign"] for row in scenario["rows"]}
    observed = {row["campaign"]: row for row in snapshot["campaigns"]}
    matched = [observed[name] for name in sorted(planned & observed.keys())]
    if not matched:
        raise HTTPException(422, "No campaign names match this experiment.")
    fields = ("impressions", "clicks", "cost_inr", "conversions", "conversion_value_inr")
    totals = metrics([sum(row[field] for row in matched) for field in fields])
    warnings = []
    missing, extra = sorted(planned - observed.keys()), sorted(observed.keys() - planned)
    if missing:
        warnings.append(f"{len(missing)} planned campaign(s) missing. Observed results cover only matched campaigns.")
    if extra:
        warnings.append(f"{len(extra)} unrelated campaign(s) excluded from observed results.")
    if (follow.end - follow.start).days + 1 != scenario["baseline_days"]:
        warnings.append(f"The follow-up window differs from the {scenario['baseline_days']}-day baseline span.")
    if abs(totals["cost_inr"] - scenario["budget"]) > Decimal("0.10") * scenario["budget"]:
        warnings.append("Observed spend differs from the forecast budget by more than 10%.")
    return dict(**follow.model_dump(mode="json", exclude={"version"}),
                source=source, totals=totals, campaigns=matched, missing=missing, extra=extra,
                warnings=warnings)
