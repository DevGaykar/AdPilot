import csv
import json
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

    def test_budget_experiment_forecast_and_followup(self):
        scenario = dict(source="Demo", cutoff="2026-12-26", lag=7, target=300,
                        goal="conversions", limit=25, before=[0, None, 0], after=[0, None, 0],
                        rows=[dict(campaign=name, baseline=amount, proposed=amount)
                              for name, amount in [("Running Shoes", 2000), ("Brand", 1000), ("New Arrivals", 0)]])
        def save():
            return self.client.post("/api/v1/experiments", files={"file": SAMPLE},
                                    data={"scenario": json.dumps(scenario)})
        response = save()
        self.assertEqual(response.status_code, 200, response.text)
        plan_id = response.json()["id"]
        path = f"{API}/{plan_id}"
        self.assertNotEqual(self.save(), path)
        self.assertEqual(save().json()["id"], plan_id)
        scenario["rows"][0]["baseline"] += 1
        scenario["rows"][0]["proposed"] += 1
        scenario["rows"][1]["baseline"] -= 1
        scenario["rows"][1]["proposed"] -= 1
        self.assertEqual(save().status_code, 422)
        plan = self.client.get(path).json()
        self.assertEqual(plan["experiment"]["after"], [10, 300, 4])
        task = plan["tasks"][0]
        def upload(version, cutoff="2027-01-08", name="Brand", day="2027-01-01"):
            sample = SAMPLE.splitlines()[0] + bytes([10]) + f"{day},{name},100,30,1500,10,6000".encode()
            return self.client.post(f"/api/v1/experiments/{plan_id}/followup", files={"file": sample},
                                    data={"details": json.dumps(dict(
                                        start="2027-01-01", end="2027-01-01", cutoff=cutoff,
                                        version=version, note="Comparable tracking"))})
        self.assertEqual(upload(0).status_code, 409)
        self.change(task, "approve")
        self.change(task, "implement")
        self.change(task, "measure", 422, through="2027-01-08", spend=1500, conversions=10)
        self.assertEqual(upload(2, "2027-01-07").status_code, 422)
        self.assertEqual(upload(2, name="Unknown").status_code, 422)
        self.assertEqual(upload(2, day="2026-12-31").status_code, 422)
        self.assertEqual(upload(2).status_code, 200)
        self.assertEqual(upload(2).status_code, 409)
        follow = self.client.get(path).json()["experiment"]["followup"]
        self.assertEqual(follow["totals"]["cpa_inr"], "150.00")
        self.assertEqual(follow["missing"], ["New Arrivals", "Running Shoes"])
        self.assertEqual(len(follow["warnings"]), 3)
        response = self.client.patch(f"/api/v1/experiments/{plan_id}/decision",
                                     json=dict(version=3, decision="adjust", note="Expand coverage"))
        self.assertEqual(response.status_code, 200)
        restored = TestClient(app).get(path).json()["experiment"]
        self.assertEqual(restored["after"], [10, 300, 4])
        self.assertEqual(restored["followup"]["decision"], "adjust")
        self.assertEqual(upload(4).status_code, 200)
        restored = self.client.get(path).json()
        self.assertNotIn("decision", restored["experiment"]["followup"])
        self.assertTrue(any(event["event"] == "decision" for event in restored["tasks"][0]["history"]))
        self.client.delete(path)
        with actions.connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM experiments").fetchone()[0], 0)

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
