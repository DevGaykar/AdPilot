"""Advisory campaign reviews. The model never controls eligibility or spend."""
import json

from providers import fallback, generate
from pydantic import BaseModel


class Suggestion(BaseModel):
    index: int
    hypothesis: str
    experiment: str
    success_check: str


class Review(BaseModel):
    suggestions: list[Suggestion]


def classify(row, target):
    cost, sales = row["cost_inr"], row["conversions"]
    if row["clicks"] < 20 or (sales < 3 and cost < 2 * target):
        return "monitor", "Collect more mature clicks and conversions before changing bids."
    if not sales:
        return "no_conversions", "Test purchase tracking, then inspect high-spend queries for intent."
    if cost > target * sales:
        return "above_target", "Segment by device and query. Test a more relevant landing page against the current one."
    if sales >= 5 and cost * 5 <= target * sales * 4:
        return "growth_test", "Check margins and lost impression share before testing extra budget with a CPA cap."
    return "on_target", "Hold bids steady and check CPA again after the next conversion window."


def enrich(items, target):
    data = [{"index": i, "signal": item["signal"],
             "metrics": {k: v for k, v in item["metrics"].items() if k != "campaign"}}
            for i, item in enumerate(items)]
    review = generate(
        instructions=(
            "For each index give a concise campaign-specific hypothesis grounded in its "
            "metrics, one controlled experiment for human review and a measurable success "
            "check against target CPA. Respect the supplied signal. For no conversions "
            "verify tracking first. Never claim causation, promise gains or invent data. "
            "Use plain text, one sentence per field."),
        payload=json.dumps({"target_cpa_inr": target, "campaigns": data}, default=str),
        schema=Review, tokens=3000)
    if sorted(s.index for s in review.suggestions) != list(range(len(items))):
        raise ValueError("Unexpected campaign references")
    advice = [s.model_dump(exclude={"index"}) for s in sorted(review.suggestions, key=lambda s: s.index)]
    if any(not value.strip() for entry in advice for value in entry.values()):
        raise ValueError("Missing advice")
    return advice


def recommend(rows, target, lag, use_ai):
    items = []
    for row in rows:
        signal, action = classify(row, target)
        items.append(dict(metrics=row, signal=signal, action=action))
    candidates = [item for item in items if item["signal"] in
                  ("no_conversions", "above_target", "growth_test")][:5]
    status = "disabled"
    if not rows:
        status = "awaiting_mature_data"
    elif use_ai:
        if not candidates:
            status = "no_candidates"
        elif reason := fallback():
            status = reason
        else:
            try:
                advice = enrich(candidates, target)
            except ValueError:
                status = "unavailable"
            else:
                for item, suggestion in zip(candidates, advice):
                    item["ai"] = suggestion
                status = "completed"
    return dict(target_cpa_inr=target, lag_days=lag, ai_status=status, recommendations=items)
