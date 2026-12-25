"""Run locally once to authorize a Google Ads Desktop OAuth client."""
import argparse
import os
from pathlib import Path

from dotenv import load_dotenv, set_key
from google_auth_oauthlib.flow import InstalledAppFlow
from fastapi import HTTPException

from google_ads import fetch

ENV = Path(__file__).with_name(".env")


def authorize():
    load_dotenv(ENV, interpolate=False)
    client = os.getenv("GOOGLE_ADS_CLIENT_ID", "").strip()
    secret = os.getenv("GOOGLE_ADS_CLIENT_SECRET", "").strip()
    if not client or not secret:
        raise SystemExit("Set GOOGLE_ADS_CLIENT_ID and GOOGLE_ADS_CLIENT_SECRET in .env first.")
    if os.environ.get("GOOGLE_ADS_REFRESH_TOKEN"):
        if input("Replace the existing Google Ads refresh token in .env? [y/N] ").lower() != "y":
            return
    flow = InstalledAppFlow.from_client_config(
        {"installed": {"client_id": client, "client_secret": secret,
                       "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                       "token_uri": "https://oauth2.googleapis.com/token"}},
        scopes=["https://www.googleapis.com/auth/adwords"], autogenerate_code_verifier=True)
    try:
        credentials = flow.run_local_server(host="127.0.0.1", port=0, timeout_seconds=300,
                                            prompt="consent", access_type="offline",
                                            authorization_prompt_message="Complete Google consent in your browser.")
    except Exception:
        raise SystemExit("Google consent failed or timed out. Check your Desktop client and try again.") from None
    if not credentials.refresh_token:
        raise SystemExit("No refresh token returned. Check consent and retry.")
    set_key(ENV, "GOOGLE_ADS_REFRESH_TOKEN", credentials.refresh_token)
    print("Google Ads authorization saved locally. Restart AdPilot and verify the account.")


def verify():
    load_dotenv(ENV, interpolate=False)
    try:
        account = fetch()
    except HTTPException as exc:
        raise SystemExit(exc.detail) from None
    print(f"Verified Google Ads account ending {account['last4']} · INR · {account['timezone']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Check access without changing credentials")
    if parser.parse_args().verify:
        verify()
    else:
        authorize()
