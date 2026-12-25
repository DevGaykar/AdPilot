import csv
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

import connect_ads
from main import app

API = "/api/v1/google-ads/"
CONFIG = dict(GOOGLE_ADS_CLIENT_ID="client", GOOGLE_ADS_CLIENT_SECRET="private",
              GOOGLE_ADS_DEVELOPER_TOKEN="dev-token", GOOGLE_ADS_REFRESH_TOKEN="refresh",
              GOOGLE_ADS_CUSTOMER_ID="123-456-7890", GOOGLE_ADS_LOGIN_CUSTOMER_ID="9876543210")
PERIOD = {"start": "2025-01-01", "end": "2025-01-31"}
ACCOUNT = dict(id="1234567890", descriptiveName="Example Ads", currencyCode="INR",
               timeZone="Asia/Kolkata")
ROW = {"segments": {"date": "2025-01-03"}, "campaign": {"id": "15", "name": 'Road, "shoes"'},
       "metrics": {"costMicros": "100120001", "impressions": "100", "clicks": "25",
                   "conversions": 0.375, "conversionsValue": 290.67333359}}


def ok(**kwargs):
    return httpx.Response(200, json=kwargs)


@patch.dict(os.environ, CONFIG)
class AdsTest(unittest.TestCase):
    client = TestClient(app, headers={"x-adpilot": "dashboard"})

    def fetch(self, **params):
        return self.client.post(API+"import", json=PERIOD | params)

    @patch("google_ads.httpx.Client.post")
    def test_import(self, post):
        post.side_effect = [
            ok(access_token="temporary"), ok(results=[{"customer": ACCOUNT}]),
            ok(results=[ROW], nextPageToken="next"),
            ok(results=[ROW | {"campaign": ROW["campaign"] | {"id": "17"}}]),
            ok(results=[ROW | {"searchTermView": {"searchTerm": 'buy "shoes", now'}}])]
        res = self.fetch()
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.headers["cache-control"], "no-store")
        result = res.json()
        rows = list(csv.DictReader(io.StringIO(result["campaigns"]["csv"])))
        self.assertEqual(rows[0]["cost_inr"], "100.120001")
        self.assertEqual(rows[0]["conversion_value_inr"], "290.673334")
        self.assertEqual(rows[0]["conversions"], "0.375000")
        self.assertNotEqual(rows[0]["campaign"], rows[1]["campaign"])
        self.assertNotIn("temporary", res.text)
        token, account, first, second, terms = post.call_args_list
        self.assertEqual(token.kwargs["data"]["grant_type"], "refresh_token")
        self.assertNotIn("headers", token.kwargs)
        self.assertEqual(first.kwargs["headers"]["login-customer-id"], "9876543210")
        self.assertEqual(first.kwargs["headers"]["developer-token"], "dev-token")
        self.assertEqual(first.kwargs["headers"]["Authorization"], "Bearer temporary")
        for request in (account, first, second, terms):
            self.assertTrue(request.args[0].endswith("/1234567890/googleAds:search"))
        self.assertEqual(second.kwargs["json"], first.kwargs["json"] | {"pageToken": "next"})
        self.assertIn("FROM search_term_view", terms.kwargs["json"]["query"])
        self.assertIn("BETWEEN '2025-01-01' AND '2025-01-31'", first.kwargs["json"]["query"])
        self.assertIn("= 'SEARCH'", first.kwargs["json"]["query"])
        for kind, endpoint in (("campaigns", "campaigns"), ("terms", "analyze")):
            report = self.client.post("/api/v1/"+endpoint+"?as_of=2025-02-01",
                                      files={"file": result[kind]["csv"].encode()})
            self.assertEqual(report.status_code, 200)

    @patch("google_ads.httpx.Client.post")
    def test_empty_terms(self, post):
        os.environ["GOOGLE_ADS_LOGIN_CUSTOMER_ID"] = ""
        post.side_effect = [ok(access_token="temporary"), ok(results=[{"customer": ACCOUNT}]),
                            ok(results=[ROW]), ok()]
        self.assertEqual(self.fetch().json()["terms"], {"csv": "", "count": 0})
        self.assertNotIn("login-customer-id", post.call_args.kwargs["headers"])

    @patch("google_ads.httpx.Client.post")
    def test_setup_and_sample(self, post):
        os.environ["GOOGLE_ADS_CUSTOMER_ID"] = "bad"
        status = self.client.get(API+"status")
        self.assertEqual(status.json()["missing"], ["GOOGLE_ADS_CUSTOMER_ID"])
        self.assertNotIn("private", status.text)
        self.assertEqual(self.fetch().status_code, 409)
        self.assertEqual(self.fetch(sample=True).json()["campaigns"]["count"], 93)
        self.assertEqual(self.fetch(end="2025-05-01").status_code, 422)
        self.assertEqual(self.fetch(start="2025-02-01").status_code, 422)
        self.assertEqual(self.fetch(query="anything").status_code, 422)
        self.assertEqual(TestClient(app).get(API+"status").status_code, 403)
        self.assertEqual(self.client.get(API+"status", headers={"origin":"https://elsewhere.test"}).status_code, 403)
        post.assert_not_called()

    @patch("google_ads.httpx.Client.post")
    def test_failures(self, post):
        for account in (ACCOUNT | {"manager": True}, ACCOUNT | {"currencyCode": "USD"}):
            post.side_effect = [ok(access_token="temporary"), ok(results=[{"customer": account}])]
            self.assertEqual(self.client.post(API+"verify").status_code, 422)
        for failure, code in [(httpx.Response(403, text="private"), 403),
                              (httpx.Response(429), 429), (httpx.ReadTimeout("private"), 502),
                              (ok(results=[ROW], nextPageToken="x"), 502)]:
            post.side_effect = [ok(access_token="temporary"), ok(results=[{"customer": ACCOUNT}]),
                                ok(results=[ROW], nextPageToken="x"), failure]
            response = self.fetch()
            self.assertEqual(response.status_code, code)
            self.assertNotIn("private", response.text)
            self.assertNotIn("csv", response.text)

    @patch("connect_ads.InstalledAppFlow.from_client_config")
    def test_desktop_oauth(self, factory):
        os.environ.pop("GOOGLE_ADS_REFRESH_TOKEN", None)
        flow = factory.return_value
        flow.run_local_server.return_value.refresh_token = "test-refresh"
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/".env"
            path.write_text("EXISTING_VALUE=ok\n", encoding="utf-8")
            with patch("connect_ads.ENV", path):
                connect_ads.authorize()
            self.assertIn("test-refresh", path.read_text())
            self.assertIn("EXISTING_VALUE=ok", path.read_text())
        self.assertEqual(flow.run_local_server.call_args.kwargs["host"], "127.0.0.1")
        self.assertTrue(factory.call_args.kwargs["autogenerate_code_verifier"])

    @patch("connect_ads.fetch", return_value={"last4": "7890", "timezone": "Asia/Kolkata"})
    @patch("builtins.print")
    def test_verify_cli(self, output, fetch):
        connect_ads.verify()
        fetch.assert_called_once_with()
        self.assertIn("7890", output.call_args.args[0])
        self.assertNotIn("1234567890", output.call_args.args[0])
