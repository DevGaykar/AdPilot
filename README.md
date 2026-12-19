# AdPilot | Search spend review
Built with Codex. Use Python 3.11+ and uv. The audit CLI uses only the standard library.

Run python audit.py for the synthetic shoe store. Run python -m unittest for tests.
For your own normalized daily Search data use the demo.csv header and run
python audit.py my.csv --as-of 2026-12-19 --target 300 --lag 7
Use the report cutoff date, target cost per purchase in INR and delay in days.
Supply one currency, one conversion goal and a single non-overlapping export.
Remove totals and metadata. Each row contributes spend once. Keyword is optional.
The search term is what the shopper typed. The keyword is the advertiser's targeting input.

Review queries by campaign after 20 eligible clicks and twice target CPA spent
with no recorded conversions. These are demo heuristics, not statistical guarantees.
Recent spend is excluded from eligibility. Any recorded conversion prevents a flag.
Confirm tracking and relevance before excluding anything. No account changes are made.
Reported search spend may omit queries. Use campaign reports separately for budget totals.

## FastAPI
Run uv run uvicorn main:app --reload and visit http://127.0.0.1:8000/docs
Run uv run python -m unittest to test both CLI and API.
GET /health checks availability. GET /api/v1/demo returns the shoe store audit.
POST /api/v1/analyze?as_of=2026-12-19&target=300&lag=7 accepts a multipart
field named file (normalized UTF-8 CSV, up to 2 MB). Results cover visible terms only.

## Campaign Performance Analytics

Open `GET /api/v1/campaigns/demo` or upload a daily campaign export from PowerShell.

```powershell
curl.exe -F "file=@campaign_demo.csv" "http://127.0.0.1:8000/api/v1/campaigns?as_of=2026-12-19"
```

Follow [campaign_demo.csv](campaign_demo.csv) and the same upload limits as the audit.
Use unique campaign names and one row per campaign per day through the cutoff.
Exclude search terms and totals. Use nonnegative values up to 10^15, whole
impressions and clicks, and up to six decimal places for INR and conversions.

Campaigns appear by descending spend. Campaign and account metrics use summed
inputs. CTR and conversion rate are percentages of impressions and clicks,
respectively. CPC and CPA divide spend by clicks and conversions. ROAS divides
conversion value by spend. Ratios round to two places or return null for zero
denominators. Recent days are included, so delayed conversions may change results.
