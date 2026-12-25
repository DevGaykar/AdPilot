"""Read-only Google Ads REST connector for one locally configured advertiser."""
import csv
import io
import os
import re
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator

VERSION = "v26"
KEYS = ("CLIENT_ID", "CLIENT_SECRET", "REFRESH_TOKEN", "DEVELOPER_TOKEN", "CUSTOMER_ID")
ACCOUNT_QUERY = ("SELECT customer.id, customer.descriptive_name, customer.currency_code, "
                 "customer.time_zone, customer.manager, customer.test_account FROM customer LIMIT 1")


def config():
    settings = {k: os.getenv("GOOGLE_ADS_" + k, "").strip() for k in (*KEYS, "LOGIN_CUSTOMER_ID")}
    for key in ("CUSTOMER_ID", "LOGIN_CUSTOMER_ID"):
        settings[key] = settings[key].replace("-", "")
    return settings


def problems(settings):
    return ["GOOGLE_ADS_" + k for k, v in settings.items()
            if (k in KEYS and not v) or (k.endswith("CUSTOMER_ID") and v and not re.fullmatch("[0-9]{10}", v))]


def local_request(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    hosts = {"localhost", "127.0.0.1", "::1", "testserver", "testclient"}
    if (not request.client or request.client.host not in hosts or request.url.hostname not in hosts
            or request.headers.get("x-adpilot") != "dashboard"):
        raise HTTPException(403, "Open AdPilot on localhost to use this integration.")
    origin = request.headers.get("origin")
    if origin and urlsplit(origin).netloc != request.url.netloc:
        raise HTTPException(403, "Use this dashboard's origin.")


class Period(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start: date
    end: date
    sample: bool = False

    @model_validator(mode="after")
    def valid_dates(self):
        if not 0 <= (self.end-self.start).days < 90:
            raise ValueError("Choose 1 to 90 days")
        return self


def query(period, terms):
    resource = "search_term_view" if terms else "campaign"
    field = "search_term_view.search_term" if terms else "metrics.conversions_value"
    return (f"SELECT campaign.id, campaign.name, segments.date, metrics.impressions, "
            f"metrics.clicks, metrics.cost_micros, metrics.conversions, {field} FROM {resource} "
            f"WHERE campaign.advertising_channel_type = 'SEARCH' "
            f"AND segments.date BETWEEN '{period.start}' AND '{period.end}'")


def post(client, url, **kwargs):
    response = client.post(url, **kwargs)
    if response.status_code == 429:
        raise HTTPException(429, "Google Ads quota reached. Try again later.")
    if response.status_code in (401, 403) or (response.is_error and "oauth2" in url):
        raise HTTPException(403, "Check OAuth consent, developer token and account access.")
    if response.is_error:
        raise HTTPException(502, "Google Ads rejected the request. Verify customer IDs and API access.")
    return response.json(parse_float=Decimal)


def search(client, settings, token, gaql):
    headers = {"Authorization": "Bearer " + token, "developer-token": settings["DEVELOPER_TOKEN"]}
    if settings["LOGIN_CUSTOMER_ID"]:
        headers["login-customer-id"] = settings["LOGIN_CUSTOMER_ID"]
    url = (f"https://googleads.googleapis.com/{VERSION}/customers/"
           f"{settings['CUSTOMER_ID']}/googleAds:search")
    body = {"query": gaql}
    seen = set()
    while True:
        page = post(client, url, headers=headers, json=body)
        yield from page.get("results", [])
        next_token = page.get("nextPageToken")
        if not next_token:
            break
        if next_token in seen or len(seen) >= 10:
            raise HTTPException(502, "Incomplete Google Ads results. Try a shorter period.")
        seen.add(next_token)
        body = {"query": gaql, "pageToken": next_token}


def sample_rows(period, terms):
    """Synthetic advertiser. No Google credentials or network calls."""
    for offset in range((period.end-period.start).days+1):
        day = period.start + timedelta(days=offset)
        for idx, (name, cost, sales) in enumerate([
                ("Road running", 850, 2), ("Brand search", 550, 5), ("City sneakers", 690, 3)]):
            variation = (day.toordinal()+idx*2) % 7
            row = {"campaign": {"id": str(101+idx), "name": name},
                   "segments": {"date": str(day)},
                   "metrics": {"impressions": 1200+variation*60, "clicks": 60+variation,
                               "costMicros": (cost+variation*20)*1000000,
                               "conversions": sales, "conversionsValue": sales*(900+idx*100)}}
            if terms:
                row["searchTermView"] = {"searchTerm": ("free running guide", "brand trainers",
                                                        "buy city sneakers")[idx]}
                row["metrics"] = {"impressions": 340, "clicks": 18, "costMicros": 125000000,
                                  "conversions": 0 if not idx else 1}
            yield row


def normalize(rows, terms):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["day", "campaign", "impressions", "clicks", "cost_inr", "conversions",
                     "search_term" if terms else "conversion_value_inr"])
    count = 0
    for row in rows:
        campaign, metrics = row["campaign"], row["metrics"]
        # The API omits zero-valued proto fields. Preserve fractional attribution.
        amount = Decimal(metrics.get("costMicros", 0))/1000000
        sales = Decimal(str(metrics.get("conversions", 0))).quantize(Decimal("0.000001"))
        if terms:
            final = row["searchTermView"]["searchTerm"]
        else:
            final = Decimal(str(metrics.get("conversionsValue", 0))).quantize(Decimal("0.000001"))
        name = f"{campaign['name']} [{campaign['id']}]"
        writer.writerow([row["segments"]["date"], name, metrics.get("impressions", 0),
                         metrics.get("clicks", 0), amount, sales, final])
        count += 1
        if output.tell() > 2_000_000:
            raise HTTPException(413, "Report exceeds 2 MB. Choose a shorter date range.")
    data = output.getvalue()
    if len(data.encode()) > 2_000_000:
        raise HTTPException(413, "Report exceeds 2 MB. Choose a shorter date range.")
    return {"csv": data if count else "", "count": count}


def fetch(period=None):
    sample = period and period.sample
    settings = config()
    if not sample and problems(settings):
        raise HTTPException(409, "Finish Google Ads setup in .env and restart AdPilot.")
    try:
        with httpx.Client(timeout=25, follow_redirects=False) as client:
            if sample:
                account = dict(descriptiveName="Sample shoe store", currencyCode="INR",
                               id="0000000000", timeZone="Asia/Kolkata", testAccount=True)
            else:
                token = post(client, "https://oauth2.googleapis.com/token", data={
                    "grant_type": "refresh_token", "client_id": settings["CLIENT_ID"],
                    "client_secret": settings["CLIENT_SECRET"],
                    "refresh_token": settings["REFRESH_TOKEN"]})["access_token"]
                account = next(search(client, settings, token, ACCOUNT_QUERY))["customer"]
                if str(account["id"]) != settings["CUSTOMER_ID"]:
                    raise HTTPException(502, "Unexpected advertiser account. Verify the customer ID.")
            if account.get("manager"):
                raise HTTPException(422, "Select a client account, not a manager account.")
            if account["currencyCode"] != "INR":
                raise HTTPException(422, "AdPilot requires an INR account. Currency conversion is unavailable.")
            today = datetime.now(ZoneInfo(account["timeZone"])).date()
            result = dict(name=account.get("descriptiveName") or "Google Ads", last4=str(account["id"])[-4:],
                          timezone=account["timeZone"], today=today, test=account.get("testAccount", False))
            if period:
                if period.end > today:
                    raise HTTPException(422, "End date is ahead of the account's local date.")
                for terms, kind in enumerate(("campaigns", "terms")):
                    rows = sample_rows(period, terms) if sample else search(
                        client, settings, token, query(period, terms))
                    result[kind] = normalize(rows, terms)
                    if not terms and not result[kind]["count"]:
                        raise HTTPException(404, "No Search campaign rows. Try another period.")
            return result
    except (httpx.HTTPError, KeyError, ValueError, TypeError, AttributeError, StopIteration,
            ZoneInfoNotFoundError, InvalidOperation) as exc:
        raise HTTPException(502, "Google Ads data could not be retrieved. Check access and retry.") from exc


router = APIRouter(prefix="/api/v1/google-ads", dependencies=[Depends(local_request)])


@router.get("/status")
def status():
    return {"missing": problems(config()), "version": VERSION}


@router.post("/verify")
def verify():
    return fetch()


@router.post("/import")
def import_ads(period: Period):
    return fetch(period)
