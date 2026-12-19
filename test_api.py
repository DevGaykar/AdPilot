import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from main import app, LIMIT

client = TestClient(app)
url = "/api/v1/analyze?as_of=2026-12-19"
sample = Path(__file__).with_name("demo.csv").read_bytes()


class ApiTest(unittest.TestCase):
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
