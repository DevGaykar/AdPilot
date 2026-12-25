import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from openai import OpenAIError

from budget_review import Explanation
from main import app


class BudgetReviewTest(unittest.TestCase):
    client = TestClient(app)
    url = "/api/v1/campaigns/budget-review"
    payload = dict(goal="roas", cap_percent=25, changes=[
        dict(index=1, baseline=100, proposed=115, conversions=5, spend=90,
             revenue=300, campaign="Private campaign")])

    @patch.dict(os.environ, AI_PROVIDER="openai", OPENAI_API_KEY="")
    def test_no_key_and_limits(self):
        self.assertEqual(self.client.post(self.url, json=self.payload).json(),
                         {"status": "missing_key"})
        for change in (dict(goal="other"), dict(cap_percent=99),
                       dict(changes=self.payload["changes"] * 6)):
            self.assertEqual(self.client.post(self.url, json=self.payload | change).status_code, 422)

    @patch.dict(os.environ, AI_PROVIDER="openai", OPENAI_API_KEY="test")
    @patch("providers.OpenAI")
    def test_anonymous_review_and_fallback(self, sdk):
        parse = sdk.return_value.__enter__.return_value.responses.parse
        parse.return_value.status = "completed"
        parse.return_value.output_parsed = Explanation(
            rationale="Higher ROAS", risk="Saturation", experiment="Run a holdout")
        result = self.client.post(self.url, json=self.payload).json()
        self.assertEqual(result["review"]["risk"], "Saturation")
        self.assertNotIn("Private campaign", parse.call_args.kwargs["input"])
        self.assertFalse(parse.call_args.kwargs["store"])
        parse.side_effect = OpenAIError("private")
        self.assertEqual(self.client.post(self.url, json=self.payload).json(),
                         {"status": "unavailable"})
