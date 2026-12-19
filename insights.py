"""Advisory campaign reviews. The model never controls eligibility or spend."""
import json
import os

from openai import OpenAI, OpenAIError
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
    with OpenAI(timeout=25, max_retries=0) as client:
        response = client.responses.parse(
            model=os.getenv("OPENAI_MODEL", "gpt-6.3-astra"), store=False,
            instructions=(
                "For each index give a concise campaign-specific hypothesis grounded in its "
                "metrics, one controlled experiment for human review and a measurable success "
                "check against target CPA. Respect the supplied signal. For no conversions "
                "verify tracking first. Never claim causation, promise gains or invent data. "
                "Use plain text, one sentence per field."),
            input=json.dumps({"target_cpa_inr": target, "campaigns": data}, default=str),
            text_format=Review, max_output_tokens=3000)
    review = response.output_parsed
    if response.status != "completed" or not review:
        raise ValueError("Incomplete response")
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
        elif not os.getenv("OPENAI_API_KEY"):
            status = "missing_key"
        else:
            try:
                advice = enrich(candidates, target)
            except (OpenAIError, ValueError):
                status = "unavailable"
            else:
                for item, suggestion in zip(candidates, advice):
                    item["ai"] = suggestion
                status = "completed"
    return dict(target_cpa_inr=target, lag_days=lag, ai_status=status, recommendations=items)
