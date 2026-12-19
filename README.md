# AdPilot | Search spend review
Day 1 prototype built with Codex. Python 3.10+, standard library only.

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
Next milestone is a FastAPI upload endpoint and a review screen with business context.

## FastAPI
Run uv run uvicorn main:app --reload and visit http://127.0.0.1:8000/docs
Run uv run python -m unittest to test both CLI and API.
GET /health checks availability. GET /api/v1/demo returns the shoe store audit.
POST /api/v1/analyze?as_of=2026-12-19&target=300&lag=7 accepts a multipart
field named file (normalized UTF-8 CSV, up to 2 MB). Results cover visible terms only.
