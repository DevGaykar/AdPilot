import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from pypdf import PdfReader

from export_reports import export
from main import app

BASE = "/api/v1/reports/"
SAMPLE = Path("campaign_demo.csv").read_bytes()


class ReportTest(unittest.TestCase):
    client = TestClient(app)

    def pages(self, response):
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["content-type"], "application/pdf")
        self.assertIn("attachment", response.headers["content-disposition"])
        self.assertEqual(response.headers["cache-control"], "no-store")
        reader = PdfReader(io.BytesIO(response.content), strict=True)
        pages = [page.extract_text() for page in reader.pages]
        for n, text in enumerate(pages, 1):
            self.assertIn(f"Page {n:02}", text)
            self.assertNotIn("None", text)
        return pages

    def upload(self, raw=SAMPLE, kind="campaigns", cutoff="2026-12-19"):
        return self.client.post(BASE+"performance", params={"kind": kind, "as_of": cutoff},
                                files={"file": ("sample.csv", raw)})

    def test_campaign_and_delay(self):
        text = self.pages(self.upload())[0]
        self.assertIn("3,000", text)
        self.assertIn("INR 0 in mature spend", text)
        self.assertIn("New Arrivals", text)
        self.assertIn("n/a", text)
        self.assertIn("INR 3,000 in mature spend", self.pages(self.upload(cutoff="2026-12-26"))[0])
        self.assertEqual(self.upload(b"invalid").status_code, 422)
        self.assertEqual(self.upload(b"x"*2000001).status_code, 413)

    def test_terms(self):
        text = self.pages(self.upload(Path("demo.csv").read_bytes(), "terms"))[0]
        self.assertIn("1,300", text)
        self.assertIn("running shoe repair", text)
        self.assertNotIn("Campaign performance", text)

    def test_pagination(self):
        rows = [f"2026-12-01,Campaign {i:03d},100,25,120,3,300" for i in range(85)]
        pages = self.pages(self.upload(SAMPLE.splitlines()[0]+b"\n"+"\n".join(rows).encode()))
        self.assertGreater(len(pages), 3)
        for i in range(85):
            self.assertIn(f"Campaign {i:03d}", "".join(pages))
        for text in pages[1:-1]:
            self.assertIn("continued", text)
            self.assertIn("Clicks", text)

    def test_budget(self):
        params = dict(source="Simulation", cutoff="2026-12-25", lag=7, target=300, goal="roas",
                      limit=25, before=[0, None, 0], after=[0, None, 0],
                      rows=[dict(campaign="Test", baseline=100, proposed=100)])
        text = self.pages(self.client.post(BASE+"budget", json=params))[0]
        self.assertIn("Projected results", text)
        params["rows"][0]["proposed"] = 150
        self.assertEqual(self.client.post(BASE+"budget", json=params).status_code, 422)

    def test_saved_and_batch(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch("actions.DB", root/"test.sqlite3"))
        saved = self.client.post("/api/v1/actions?kind=campaigns&as_of=2026-12-26",
                                 files={"file": SAMPLE}).json()["id"]
        pages = self.pages(self.client.get(BASE+f"plans/{saved}"))
        self.assertIn("Decision register", pages[-1])
        self.assertIn("Mature days only", pages[0])
        export(root, [saved])
        self.assertEqual(len(PdfReader(next(root.glob("*.pdf"))).pages), len(pages))
        self.assertEqual(self.client.get(BASE+"plans/999").status_code, 404)
