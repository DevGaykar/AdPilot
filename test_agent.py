import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from agent import Advice, Plan
from main import app
from usage import usage


class AgentTest(unittest.TestCase):
    client = TestClient(app)
    url = "/api/v1/copilot/"
    question = {"question": "Rank returns and suggest improvements"}
    tool = dict(topic="rank", metric="roas", ascending=False, follow_up=False)
    result = dict(topic="rank", metric="roas", facts={}, rows=[{"id": 1, "roas": 4.2}])

    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch("usage.DB", Path(root) / "test.sqlite3"))
        self.enterContext(patch.dict(os.environ, AI_PROVIDER="gemini", GEMINI_API_KEY="test",
                                     COPILOT_DAILY_CALLS="2"))

    @patch("agent.generate")
    def test_multi_tool_and_cap(self, generate):
        generate.side_effect = [
            Plan(tools=[self.tool, self.tool | {"topic": "recommend"}]),
            Advice(insight="Review #1.", next_step="Test intent.", caution="Watch margins.")]
        plan = self.client.post(self.url+"plan", json=self.question).json()
        self.assertEqual(len(plan["tools"]), 2)
        request = self.question | {"results": [self.result]}
        answer = self.client.post(self.url+"answer", json=request).json()
        self.assertEqual(answer["insight"], "Review #1.")
        self.assertEqual(answer["usage"]["remaining"], 0)
        self.assertEqual(self.client.post(self.url+"plan", json=self.question).json()["status"], "limit")
        self.assertEqual(generate.call_count, 2)

    @patch("agent.generate")
    def test_bad_references_and_duplicate_calls(self, generate):
        generate.side_effect = [Plan(tools=[self.tool, self.tool]),
                                Advice(insight="Spend more on #9", next_step="Test", caution="Risk")]
        self.assertEqual(self.client.post(self.url+"plan", json=self.question).json()["status"], "unavailable")
        payload = self.question | {"results": [self.result]}
        self.assertEqual(self.client.post(self.url+"answer", json=payload).json()["status"], "unavailable")

    @patch("agent.generate")
    def test_input_limits_and_local(self, generate):
        for route, payload in [
            ("plan", {"history": [{"topic": "rank", "metric": "roas"}]*5}),
            ("answer", {"results": [self.result | {"rows": [{"campaign": "private"}]}]}),
            ("answer", {"results": [self.result]*4})]:
            self.assertEqual(self.client.post(self.url+route, json=self.question | payload).status_code, 422)
        os.environ["AI_PROVIDER"] = "local"
        self.assertEqual(self.client.post(self.url+"plan", json=self.question).json()["status"], "disabled")
        generate.assert_not_called()
        self.assertEqual(usage()["remaining"], 2)

    def test_concurrent_quota(self):
        def attempt(_):
            try:
                usage(reserve=True)
                return 1
            except OverflowError:
                return 0
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(attempt, range(8))), 2)
        self.assertEqual(usage()["remaining"], 0)

    @patch.dict(os.environ, AI_PROVIDER="openai", OPENAI_API_KEY="test")
    @patch("providers.OpenAI")
    def test_openai_agent(self, sdk):
        parse = sdk.return_value.__enter__.return_value.responses.parse
        parse.return_value.status = "completed"
        parse.return_value.output_parsed = Plan(tools=[self.tool])
        self.assertEqual(self.client.post(self.url+"plan", json=self.question).json()["tools"], [self.tool])
        self.assertFalse(parse.call_args.kwargs["store"])
