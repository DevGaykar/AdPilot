import json
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from openai import OpenAIError

from copilot import Intent
from main import app


@patch("copilot.usage", new=lambda **kw: None)
class CopilotTest(unittest.TestCase):
    client = TestClient(app)
    url = "/api/v1/copilot"

    @patch.dict(os.environ, AI_PROVIDER="openai", OPENAI_API_KEY="")
    @patch("providers.OpenAI")
    def test_local_and_validation(self, sdk):
        response = self.client.post(self.url, json={"question": "Best CPA?"})
        self.assertEqual(response.json(), {"status": "missing_key"})
        for query in ({"question": " "}, {"question": "q" * 501},
                      {"question": "test", "csv": "private"},
                      {"question": "test", "previous_metric": "invalid"}):
            self.assertEqual(self.client.post(self.url, json=query).status_code, 422)
        sdk.assert_not_called()

    @patch.dict(os.environ, AI_PROVIDER="openai", OPENAI_API_KEY="test")
    @patch("providers.OpenAI")
    def test_follow_up_and_failure(self, sdk):
        parse = sdk.return_value.__enter__.return_value.responses.parse
        payload = dict(question="And its CPA?", previous_topic="rank", previous_metric="roas")
        parse.return_value.status = "completed"
        parse.return_value.output_parsed = Intent(topic="compare", metric="cpa_inr",
                                                 ascending=True, follow_up=True)
        data = self.client.post(self.url, json=payload).json()
        self.assertEqual(data["intent"]["topic"], "compare")
        self.assertEqual(json.loads(parse.call_args.kwargs["input"]), payload)
        self.assertFalse(parse.call_args.kwargs["store"])
        parse.return_value.status = "incomplete"
        self.assertEqual(self.client.post(self.url, json=payload).json(), {"status": "unavailable"})
        parse.side_effect = OpenAIError("private error")
        self.assertEqual(self.client.post(self.url, json=payload).json(), {"status": "unavailable"})
