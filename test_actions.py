import csv
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import actions
from main import app

API = "/api/v1/actions"
SAMPLE = Path("campaign_demo.csv").read_bytes()


class ActionTest(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch("actions.DB", Path(root) / "test.sqlite3"))
        self.client = TestClient(app)

    def save(self, data=SAMPLE, kind="campaigns", cutoff="2026-12-26"):
        res = self.client.post(API, params=dict(kind=kind, as_of=cutoff), files={"file": data})
        self.assertEqual(res.status_code, 200, res.text)
        return API + "/" + str(res.json()["id"])

    def change(self, task, event, status=200, **kw):
        response = self.client.patch(f"{API}/tasks/{task['id']}",
                                     json=dict(version=task["version"], event=event, **kw))
        self.assertEqual(response.status_code, status, response.text)
        if status == 200:
            task["version"] += 1
        return response.json()

    def test_persistence_decisions_and_export(self):
        path = self.save()
        plan = self.client.get(path).json()
        self.assertEqual(plan["health"], 33)
        task = plan["tasks"][0]
        self.assertEqual(task["priority"], "High")
        self.change(task, "implement", 409)
        stale = task.copy()
        self.change(task, "edit", note="=Check intent")
        self.change(stale, "approve", 409)
        self.change(task, "reject")
        self.assertEqual(len(self.client.get(path+"/export").text.splitlines()), 1)
        self.change(task, "reopen")
        self.change(task, "approve")
        self.change(task, "edit", 409, note="change")
        self.change(task, "implement")
        self.change(task, "measure", 422, through="2026-12-01", spend=600, conversions=3)
        self.change(task, "measure", through="2027-01-10", spend=600, conversions=3)
        self.assertEqual(path, self.save())
        restored = TestClient(app).get(path).json()["tasks"][0]
        self.assertEqual(restored["status"], "measured")
        self.assertEqual(restored["outcome"]["conversions"], "3")
        self.assertEqual(len(restored["history"]), 7)
        export = list(csv.reader(self.client.get(path+"/export").text.splitlines()))
        self.assertEqual(export[1][4], "'=Check intent")
        self.assertEqual(self.client.delete(path).status_code, 200)
        self.assertEqual(self.client.get(path).status_code, 404)
        with actions.connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM events").fetchone()[0], 0)

    def test_terms_and_spike(self):
        terms = self.client.get(self.save(Path("demo.csv").read_bytes(), "terms", "2026-12-19")).json()
        self.assertEqual(len(terms["tasks"]), 2)
        self.assertEqual(float(terms["review_inr"]), 1300)
        rows = [f"2026-12-{i:02d},Example,100,25,{200 if i==8 else 100},1,300"
                for i in range(1, 9)]
        path = self.save(SAMPLE.splitlines()[0]+b"\n"+"\n".join(rows).encode())
        spike = self.client.get(path).json()["tasks"][0]
        self.assertEqual(spike["title"], "Investigate spend spike")
        self.assertEqual(float(spike["average"]), 100)
        self.assertEqual(len(self.client.get(API).json()), 2)

    def test_duplicate_and_empty(self):
        with ThreadPoolExecutor(max_workers=3) as pool:
            paths = list(pool.map(lambda _: self.save(), range(3)))
        self.assertEqual(len(set(paths)), 1)
        empty = self.save(cutoff="2026-12-19")
        self.assertEqual(self.client.get(empty).json()["tasks"], [])
        self.assertEqual(len(self.client.get(API).json()), 2)

    @patch("actions.fallback", return_value=None)
    @patch("actions.usage")
    @patch("actions.generate")
    def test_review(self, generate, usage, fallback):
        path = self.save(Path("demo.csv").read_bytes(), "terms")
        task = self.client.get(path).json()["tasks"][0]
        generate.return_value = actions.Guidance(rationale="Low intent", experiment="Check traffic",
                                                  stop_condition="Lost conversions")
        self.change(task, "review")
        payload = generate.call_args.kwargs["payload"]
        self.assertNotIn(task["term"], payload)
        self.assertNotIn(task["campaign"], payload)
        usage.side_effect = OverflowError
        self.change(task, "review", 429)
        restored = self.client.get(path).json()["tasks"][0]
        self.assertEqual(restored["advice"]["experiment"], "Check traffic")
        self.assertEqual(restored["status"], "pending")
