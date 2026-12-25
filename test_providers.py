import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx2 as httpx
from fastapi.testclient import TestClient

from main import app


@patch.dict(os.environ, {"GEMINI_API_KEY": "fake-google", "OPENAI_API_KEY": "fake-openai"},
            clear=False)
@patch("copilot.usage", new=lambda **kw: None)
class ProviderTest(unittest.TestCase):
    client = TestClient(app)

    def ask(self):
        return self.client.post("/api/v1/copilot", json={"question": "Best ROAS?"}).json()

    @patch("providers.OpenAI")
    @patch("providers.genai.Client")
    def test_selection(self, gemini, openai):
        for name in ("local", "typo", "openai", "gemini"):
            os.environ["AI_PROVIDER"] = name
            expected = name if name in ("gemini", "openai") else "local"
            self.assertEqual(self.client.get("/api/v1/provider").json(), {"provider": expected})
            os.environ[name.upper() + "_API_KEY"] = " "
            self.assertEqual(self.ask()["status"], "disabled" if expected == "local" else "missing_key")
        gemini.assert_not_called()
        openai.assert_not_called()

    @staticmethod
    def reply(data, reason="STOP"):
        return httpx.Response(200, json={"candidates": [
            {"content": {"role": "model", "parts": [{"text": json.dumps(data)}]},
             "finishReason": reason}]})

    @patch("httpx2.HTTPTransport.handle_request")
    def test_gemini_wire_format(self, send):
        os.environ.pop("AI_PROVIDER", None)
        os.environ.pop("GEMINI_MODEL", None)
        self.assertEqual(self.client.get("/api/v1/provider").json(), {"provider": "gemini"})
        intent = dict(topic="rank", metric="roas", ascending=False, follow_up=False)
        send.return_value = self.reply(intent)
        self.assertEqual(self.ask(), {"status": "completed", "intent": intent})
        request = send.call_args.args[0]
        self.assertIn("gemini-3.5-flash-lite:generateContent", str(request.url))
        self.assertEqual(request.headers["x-goog-api-key"], "fake-google")
        self.assertIn("responseJsonSchema", json.loads(request.content)["generationConfig"])
        os.environ["GEMINI_MODEL"] = "alternate"
        send.return_value = self.reply(dict(rationale="Return", risk="Demand", experiment="Test"))
        result = self.client.post("/api/v1/campaigns/budget-review", json={
            "goal": "roas", "cap_percent": 25, "changes": [dict(
                index=1, baseline=100, proposed=110, spend=90, revenue=500, conversions=5)]})
        self.assertEqual(result.json()["status"], "completed")
        self.assertIn("alternate:generateContent", str(send.call_args.args[0].url))
        send.return_value = self.reply({"suggestions": [
            dict(index=i, hypothesis="Intent", experiment="Check", success_check="CPA")
            for i in (0, 1)]})
        result = self.client.post("/api/v1/campaigns/insights?as_of=2026-12-26&use_ai=true",
                                  files={"file": Path("campaign_demo.csv").read_bytes()})
        self.assertEqual(result.json()["ai_status"], "completed")
        self.assertNotIn(b"Running Shoes", send.call_args.args[0].content)

    @patch("providers.OpenAI")
    @patch("httpx2.HTTPTransport.handle_request")
    def test_no_cloud_failover(self, send, openai):
        os.environ["AI_PROVIDER"] = "gemini"
        for response in (self.reply({}, "SAFETY"), self.reply({"topic": "invalid"}),
                         httpx.Response(429, json={"error": {"message": "quota"}})):
            send.return_value = response
            self.assertEqual(self.ask(), {"status": "unavailable"})
        self.assertEqual(send.call_count, 3)
        openai.assert_not_called()
