import os
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from openai import OpenAIError
from insights import Review, Suggestion
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)
sample_csv = Path(__file__).with_name("campaign_demo.csv").read_bytes()


def upload(query="", sample=sample_csv):
    return client.post("/api/v1/campaigns/insights?as_of=2026-12-26" + query,
                       files={"file": sample})


def response(*indices):
    review = Review(suggestions=[
        Suggestion(index=i, hypothesis=f"Reason {i}", experiment="Test copy",
                   success_check="Compare CPA") for i in indices])
    return SimpleNamespace(status="completed", output_parsed=review)


@patch.dict(os.environ, AI_PROVIDER="openai", OPENAI_API_KEY="test")
@patch("providers.OpenAI", autospec=True)
class InsightTest(unittest.TestCase):
    def test_local(self, sdk):
        data = upload().json()
        self.assertEqual(data["ai_status"], "disabled")
        self.assertEqual([r["signal"] for r in data["recommendations"]],
                         ["above_target", "growth_test", "monitor"])
        self.assertEqual(upload("&target=125").json()["recommendations"][1]["signal"], "on_target")
        self.assertEqual(upload("&target=0").status_code, 422)
        self.assertEqual(upload("&use_ai=true", b"bad").status_code, 422)
        sdk.assert_not_called()

    def test_delay(self, sdk):
        raw = sample_csv.splitlines()[0] + (
            b"\n2026-12-19,A,100,20,600,0,0\n2026-12-20,A,100,30,50,5,500")
        self.assertEqual(upload("", raw).json()["recommendations"][0]["signal"], "no_conversions")
        self.assertEqual(upload("&lag=9&use_ai=true", raw).json()["ai_status"], "awaiting_mature_data")
        sdk.assert_not_called()

    def test_model(self, sdk):
        parse = sdk.return_value.__enter__.return_value.responses.parse
        parse.return_value = response(1, 0)
        data = upload("&use_ai=true").json()
        self.assertEqual(data["ai_status"], "completed")
        self.assertEqual(data["recommendations"][0]["ai"]["hypothesis"], "Reason 0")
        self.assertNotIn("ai", data["recommendations"][2])
        self.assertNotIn("Running Shoes", parse.call_args.kwargs["input"])
        self.assertFalse(parse.call_args.kwargs["store"])

    def test_fallback(self, sdk):
        parse = sdk.return_value.__enter__.return_value.responses.parse
        parse.side_effect = [response(0, 0), OpenAIError("private")]
        for _ in range(2):
            data = upload("&use_ai=true").json()
            self.assertEqual(data["ai_status"], "unavailable")
            self.assertNotIn("ai", data["recommendations"][0])
            self.assertNotIn("private", str(data))
        os.environ.pop("OPENAI_API_KEY")
        self.assertEqual(upload("&use_ai=true").json()["ai_status"], "missing_key")
