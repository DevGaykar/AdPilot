import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from main import app, LIMIT

client = TestClient(app)
url = "/api/v1/analyze?as_of=2026-12-19"
sample = Path(__file__).with_name("demo.csv").read_bytes()


class ApiTest(unittest.TestCase):
    def test_dashboard(self):
        self.assertIn('/static/app.js', client.get('/').text)
        for asset in ('app.js', 'style.css'):
            self.assertEqual(client.get('/static/' + asset).status_code, 200)
        self.assertEqual(client.get('/samples/terms').content, sample)
        self.assertEqual(client.get('/samples/main.py').status_code, 404)

    def test_health(self):
        self.assertEqual(client.get("/health").json(), {"status": "ok"})

    def test_demo_upload(self):
        demo = client.get("/api/v1/demo").json()
        self.assertEqual(float(demo["reported_inr"]), 8160)
        self.assertEqual(float(demo["review_inr"]), 1300)
        self.assertEqual(client.post(url, files={"file": sample}).json(), demo)

    def test_bad_csv(self):
        for raw in (b"", b"bad,header", b"\xff"):
            self.assertEqual(client.post(url, files={"file": raw}).status_code, 422)

    def test_limit(self):
        self.assertEqual(client.post(url, files={"file": b"x"*(LIMIT+1)}).status_code, 413)

    def test_target(self):
        self.assertEqual(client.post(url+"&target=0", files={"file": sample}).status_code, 422)


class CampaignTest(unittest.TestCase):
    sample = Path(__file__).with_name("campaign_demo.csv").read_bytes()

    def upload(self, raw):
        return client.post("/api/v1/campaigns?as_of=2026-12-19", files={"file": raw})

    def test_weighted_metrics(self):
        result = self.upload(self.sample).json()
        self.assertEqual([day["day"] for day in result["daily"]],
                         ["2026-12-17", "2026-12-18", "2026-12-19"])
        self.assertEqual(float(result["daily"][1]["cost_inr"]), 2600)
        self.assertIsNone(result["daily"][2]["roas"])
        self.assertEqual(result, client.get("/api/v1/campaigns/demo").json())
        running, brand, new = result["campaigns"]
        self.assertEqual(running["campaign"], "Running Shoes")
        self.assertEqual(brand["clicks"], 200)
        self.assertEqual(float(brand["ctr_pct"]), 5)
        self.assertEqual(float(brand["cpa_inr"]), 125)
        for key in ("cpc_inr", "conversion_rate_pct", "cpa_inr", "roas"):
            self.assertIsNone(new[key])
        for key, value in dict(cost_inr=3000, ctr_pct=2.86, cpc_inr=10,
                               conversion_rate_pct=3.33, cpa_inr=300, roas=4).items():
            self.assertEqual(float(result["totals"][key]), value)

    def test_validation(self):
        header, first, *_ = self.sample.splitlines()
        for raw in (sample, header, self.sample + b"\n" + first,
                    self.sample.replace(b"12-19", b"12-20"),
                    self.sample.replace(b"5000", b"NaN"),
                    self.sample.replace(b"1000,", b"10,")):
            self.assertEqual(self.upload(raw).status_code, 422)
        self.assertEqual(self.upload(b"x" * (LIMIT + 1)).status_code, 413)

    def test_fractional_conversions(self):
        raw = self.sample.splitlines()[0] + b"\n2026-12-19,A,100,1,10.25,0.5,0"
        self.assertEqual(float(self.upload(raw).json()["totals"]["cpa_inr"]), 20.5)
