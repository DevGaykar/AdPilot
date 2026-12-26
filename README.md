# AdPilot | Interactive search advertising dashboard

AdPilot helps small business owners find search ad spend worth reviewing, test a budget change and record what happened. The local demo works with synthetic reports and requires no API keys.

## Runnable release

Install [uv](https://docs.astral.sh/uv/) and use Python 3.11 or later. Clone the tagged source and start AdPilot locally.

```sh
git clone --branch v0.1.0 https://github.com/DevGaykar/AdPilot.git
cd AdPilot
uv sync --locked
uv run --locked uvicorn main:app --host 127.0.0.1 --port 8000
```

Open [AdPilot](http://127.0.0.1:8000/) and follow the [Budget Experiments walkthrough](#demo-a-budget-experiment). If Windows rejects a uv hardlink, retry installation with `uv sync --locked --link-mode copy`. Keep this single-user app on loopback.

Challenge reviewers can find the development stages, Codex model and effort record, and verification commands in the [Codex Evidence Pack](CODEX_EVIDENCE.md). Repository guidance is in [AGENTS.md](AGENTS.md).

## Public synthetic demo

The public demo uses a temporary SQLite database per browser session. Workspaces expire after one hour or a service restart. Only bundled synthetic CSVs are accepted, and cloud model calls and Google Ads import are disabled. Use synthetic test notes as well. The hosted configuration uses one worker because workspace assignments are held in process memory.

The included [Render configuration](render.yaml) defines a free Python web service with no credentials. For a manual [Render Web Service](https://render.com/docs/web-services), use the build and start commands in that file and set `ADPILOT_PUBLIC_DEMO=1`. The free service can sleep while idle, and its local files are ephemeral. See [Render's free service limits](https://render.com/docs/free).

Run the public workflow check with Edge and no model keys.

```sh
uv run --locked --with playwright python check_dashboard.py --public-demo
uv run --locked --with playwright python check_dashboard.py --public-url https://YOUR-DEMO-HOST
```

The public check saves a scenario, records approval and implementation, loads the included follow-up, verifies the comparison and PDF, and opens a second browser context to test workspace isolation.
The dashboard runs locally with no frontend build or API key required.

### Google Ads import

Open **Google Ads → Try sample data**, choose a reporting period and select
**Import sample reports**. This uses a synthetic advertiser without contacting
Google. Try Budget Lab, inspect the flagged searches, then download a PDF.

For a real account, AdPilot reads Search campaign totals and visible queries
for one configured INR advertiser. Run it on localhost. It has no user login.
Anyone with access to the local instance can read the configured reports.

1. Obtain a [Google Ads developer token](https://developers.google.com/google-ads/api/docs/api-policy/developer-token)
   with the access level required for your advertiser. A test-only token
   does not grant production access.
2. [Enable the Google Ads API](https://developers.google.com/google-ads/api/docs/oauth/cloud-project)
   and create a Desktop OAuth client. Configure consent and add your Google
   identity as a test user if your app requires it.
3. If you already have a local `.env`, append the Google Ads block from
   `.env.example` without overwriting your AI settings. Otherwise copy the
   example to `.env`. Set `GOOGLE_ADS_CLIENT_ID`, `GOOGLE_ADS_CLIENT_SECRET`,
   `GOOGLE_ADS_DEVELOPER_TOKEN` and the advertiser's 10-digit
   `GOOGLE_ADS_CUSTOMER_ID`. For access via a manager, also set
   `GOOGLE_ADS_LOGIN_CUSTOMER_ID` to the manager ID.
4. Run `uv run python connect_ads.py` and approve the browser consent flow.
   The helper saves the refresh token in your local plaintext `.env`. You can
   instead supply an existing `GOOGLE_ADS_REFRESH_TOKEN`. Shell variables
   take precedence. Check access with `uv run python connect_ads.py --verify`.
5. Restart the server. Choose **Google Ads → My account → Verify connection**.
   Confirm the advertiser, choose 1–90 days and select **Import reports**.

The [Google Ads OAuth scope](https://developers.google.com/google-ads/api/rest/auth)
is broad. Use an account with read-only Ads access where possible. AdPilot
only issues reporting queries through [Google Ads Search](https://developers.google.com/google-ads/api/rest/common/search).
It does not send mutations, automatically refresh data or save credentials in
the browser. Revoke access in your Google account and remove the local token
to disconnect. Keep the API keys and refresh token out of Git.

**Report semantics**

- Date presets exclude today in the advertiser's timezone. The conversion
  lag runs from the account's current day, even for historical imports.
- Spend is converted from micros. Fractional conversions and conversion
  values are rounded to six decimal places. Check that conversion values
  represent revenue in INR before interpreting ROAS. Campaign IDs distinguish
  identically named campaigns.
- The [search term view](https://developers.google.com/google-ads/api/fields/latest/search_term_view)
  can omit queries. An empty result clears the previous terms. Totals come
  from the campaign report. Both imports must finish before replacing data.
- Each normalized report has a 2 MB limit. Shorten the range if necessary.
  Imports stay in tab memory unless saved in Action Center or downloaded.
  The import itself never sends metrics to an AI provider.

### Automated PDF performance reports

Select **Download PDF after upload** in the upload dialog to generate a report
after a successful CSV import. The option lasts for the current tab. You can
also download reports directly from the dashboard.

| View | PDF contents |
| --- | --- |
| Overview, Campaigns, AI insights | All reported campaign metrics, spend bars and local recommendations based on mature days |
| Search terms | Flagged spend, query breakdown and review criteria |
| Budget Lab | Current slider positions, limits, allocations and baseline versus scenario estimates |
| Action Center | Selected saved snapshot plus decisions, saved AI reviews and recorded outcomes |

Dashboard PDFs are generated in memory. They require no model calls and do not
save a new plan. Only saved plans include saved AI commentary. Saved campaign
snapshots contain mature days only. Reports use INR, and `n/a` marks undefined
ratios. Review files for sensitive names, queries and instructions before sharing.

For recurring exports, run either command from the project root manually or
with a local scheduler. No schedule or email delivery is enabled automatically.

```powershell
uv run python export_reports.py --all
uv run python export_reports.py --plan 1 --plan 2 --out output/pdf
```

Use IDs from the saved-plan selector. Each run refreshes the matching local
files in the output folder. The default `output/pdf/` folder is ignored by Git.
Deleting a saved plan leaves previously downloaded PDFs on disk.

### Action Center

Open [Action Center](http://127.0.0.1:8000/#actions) and choose **Save plan**
to try the full workflow with demo data. Use **Upload CSV** for your own report.
Campaigns and search terms use independent plans. Saving identical file bytes,
report type, cutoff, CPA target and lag reopens the original decisions.

1. Select a priority in the queue. **View saved report** shows the source
   metrics even after a restart. Campaign plans use mature days only.
2. Review the local suggestion and evidence. **Get AI review** optionally
   sends unnamed metrics and a standard action description to the chosen
   provider. Each attempt uses one Copilot call. **Use AI draft** opens the
   proposed experiment and stop condition for editing. Confirm to save the edit.
3. Approve or reject the plan for that action. Reopen a decision to change
   it before implementation. Export approved, implemented and measured
   actions as CSV. AdPilot never posts changes to advertising accounts.
4. After making the change yourself, select **Mark implemented**. Record
   follow-up spend and conversions from a comparable period with **Log results**.
   The displayed CPA comparison is observational. The history preserves
   earlier measurements, edits and decisions with UTC timestamps.

Campaign health is the share of mature spend on campaigns at or below target
CPA. High priority covers flagged zero-conversion campaigns, flagged CPA at
least twice target and a latest mature day at least 50% above the previous
seven consecutive days' nonzero average. Other above-target and growth tests
are medium priority. Search term plans identify exact-match negative candidates
for manual review. Spend flagged for review is not a savings forecast.

Saved plans live in the local SQLite file `.adpilot.sqlite3` beside the server.
It contains report metrics, names, search terms, decisions, notes and AI reviews
in plaintext. Raw CSV files and API keys are excluded. Keep the server on
localhost. Anyone with access to this unauthenticated instance can read or change
the same plans. **Delete plan** removes the report and its linked records.
The browser test uses a separate temporary database. To test one Gemini review
with synthetic metrics, run
`uv run --locked --with playwright python check_dashboard.py --live-action`.

### Choose an AI provider

Gemini is the default for optional AI features. Without a key, AdPilot uses
local calculations and question matching. To enable Gemini in PowerShell,
run `Copy-Item .env.example .env` once if you have no existing `.env`.
Edit `.env` in the project root, then restart the server. Environment
variables take precedence over the file.

| AI_PROVIDER | Server key | Default model |
| --- | --- | --- |
| gemini | GEMINI_API_KEY | gemini-3.5-flash-lite |
| openai | OPENAI_API_KEY | gpt-6.3-astra |
| local | None | Cloud features off |

Use a [Google AI Studio key](https://aistudio.google.com/apikey) from a
free-tier project to avoid charges. Check [Google’s pricing](https://ai.google.dev/gemini-api/docs/pricing)
before use. AdPilot cannot enforce a billing tier. Free-tier inputs may be
used to improve Google products. Use synthetic data for demos.

To use OpenAI, explicitly set `AI_PROVIDER=openai` and provide its key.
Optional model overrides are `GEMINI_MODEL` and `OPENAI_MODEL`. Missing keys,
quota errors and failed responses fall back locally without contacting a
second provider. Unknown provider names select local mode. Keep keys out
of Git and restrict server access. The app has no authentication.

### Marketing Copilot 2.0

Open **Copilot** from the dashboard header. On the demo reports, try this conversation.

1. Ask “Which campaign has the highest ROAS?” and follow up with “What is its CPA?”
2. Ask “Where am I wasting search spend?” to see the separate search term audit.
3. Ask “Simulate ₹50,000 for conversions”, then “What about aggressive?” and
   “And for ROAS?” Choose **Open Budget Lab** to inspect the resulting allocation.
4. Adjust a slider and ask “Explain my current plan” while Budget Lab is open.

Local mode matches common English questions and full campaign names. Rankings
use all reported days. Recommendations and simulations respect conversion lag.
Each answer shows its report source. The conversation stays in tab memory and
clears on a report change, reload or **New chat**. Copilot uses the previous
answer for follow-ups. It does not modify advertising accounts.

Try **Use Gemini** and ask “Rank campaigns by ROAS and recommend which campaigns
to improve.” Check the ranked returns and mature CPA table against the AI review.
Ask “How should I distribute ₹75,000 to maximize conversions?” to see the
allocation and open the same scenario in Budget Lab.

| Mode | Model requests per question | What happens |
| --- | --- | --- |
| Local (default) | 0 | Match common questions and compute answers locally |
| Lite | 1 | Plan up to three read-only analyses, then show calculated results |
| Full | Up to 2 | Also generate a summary, next step and caution from numerical evidence |

The plan endpoint receives the question and up to four prior topic, metric
and budget settings. Full mode sends the question, settings and selected
numerical results (up to eight campaigns per analysis) to the answer endpoint.
Campaign IDs are resolved to names in the browser. Anything typed into the
question, including names, goes to the chosen provider. Use synthetic data.
Review AI interpretations against the tables. They can be wrong.

`COPILOT_DAILY_CALLS` defaults to 20 attempted model calls across all tabs per
UTC day. Set it to 0 to disable Copilot cloud requests. The counter uses
`.copilot-usage.sqlite3` and persists across restarts. It includes failed
attempts, Action Center reviews and the original classification endpoint. Standalone Insights
and Budget Lab reviews have separate calls outside this cap. The counter
does not measure provider credits or enforce billing limits.

The normal browser suite uses simulated providers. To run one live Gemini
turn with the built-in synthetic data, use
`uv run --locked --with playwright python check_dashboard.py --live-gemini`.

### Try the Budget Lab

Open [Budget lab](http://127.0.0.1:8000/#budget) with the synthetic data.
Set the period budget to ₹50,000, choose **Maximize ROAS** and select
**Aggressive**. Compare the estimates to the same ₹50,000 distributed by
historical spend share. Drag Brand Search down to see how the other campaigns
absorb its budget. **Optimize** releases that constraint. **Export CSV**
downloads the scenario for review. Switching tabs resets the simulation.

The simulator runs in your browser using mature campaign totals from the
insights endpoint. Use up to 500 campaigns and a whole-rupee period budget
from ₹1 to ₹10 billion. Choose a period comparable to the mature data.
Baseline shares use largest-remainder rounding. The change limits of 10%,
25% or 40% apply to each rounded baseline, not to historical spend.
Low-evidence shares stay fixed. Reallocation requires 20 clicks, three
conversions, positive spend and positive historical value for the objective.

The model scales historical conversions and revenue by the square root of
scenario spend divided by historical spend, with zero contribution for
zero historical spend. This is an illustrative diminishing-returns assumption.
It has not been calibrated to auction data. Campaigns are treated independently.
Sample labels describe evidence volume and carry no statistical confidence level.
The optimizer selects incremental rupees by marginal modeled gain within
each limit. With fixed spend, maximizing conversions also minimizes CPA.
Maximizing ROAS instead prioritizes revenue. Verify forecasts with a controlled
experiment before making account changes.

**Explain with AI** calls `POST /api/v1/campaigns/budget-review` only on request.
The model receives the objective, limit and up to five largest changes by
row number with historical spend, conversions and revenue. It provides
commentary only. Keep this unauthenticated server local, especially when
using a paid key. Without a key, simulation and export still work.

### Demo a budget experiment

1. Start with the built-in campaign demo. In Budget Lab, enter **₹50,000**, select **Maximize ROAS** and **Balanced · ±25%**, then click **Save experiment**.
2. In Action Center, expand the saved allocations. Review the test instructions and stop condition in the action queue. Approve the action and mark it implemented to simulate recording a manual ad account change.
3. Upload [demo_experiment_followup.csv](demo_experiment_followup.csv) with **2026-12-22** through **2027-01-04** as the window and **2027-01-11** as the data cutoff. The CSV is synthetic and uses the same four campaign names as the built-in demo.
4. Compare the historical split estimate, saved forecast and observed results. Record **Continue**, **Adjust**, or **Stop**, explain the decision, then download the plan PDF.

The experiment keeps its original forecast even if you upload a different dashboard report. Follow-ups use the experiment's conversion lag and match campaign names exactly. Missing and extra campaigns, a different window length, and spend differences above 10% are flagged. Observed figures use only matched campaigns and are descriptive. The demo runs locally without AI credentials or a Google Ads connection.

Run `node --test test_optimizer.js` for the allocation tests using Node.js 22+.

### Demo walkthrough

1. In **Overview**, switch the daily trend from spend to ROAS. Hover or touch
   a point to inspect the reported date. Only days present in the CSV are plotted.
2. Open **Campaigns** and search for Brand. The dashboard starts with a synthetic
   14-day export covering four campaigns. The smaller API example is available
   from **Upload CSV**.
3. In **Search terms**, inspect the separate shoe store sample and its INR 1,300
   of eligible spend to review. The two sample exports are independent.
4. Open **AI insights** for local recommendations. Use **Generate AI insights**
   only if you want to send aggregate metrics to the selected provider.

Use **Upload CSV** to replace either report. Adjust its cutoff, target and lag
in report settings. The cutoff validates the export and determines conversion
age. Overview includes recent rows while insights use mature rows only.
Files stay in tab memory and are posted to the local API for analysis.
Reload to clear both temporary reports or choose **Restore demo** for one report.
These actions leave explicitly saved Action Center plans intact.

Run `uv run python -m unittest` for backend tests. On a machine with Microsoft
Edge, run `uv run --with playwright python check_dashboard.py` for the browser
workflow. It starts a temporary local server with the API key unset.

## Search term CLI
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

## Campaign insights

Run the server locally with `uv run uvicorn main:app`. Try the same campaign
export one week later so all three campaigns have mature data.

```powershell
curl.exe -F "file=@campaign_demo.csv" "http://127.0.0.1:8000/api/v1/campaigns/insights?as_of=2026-12-26&target=300&lag=7"
```

Each recommendation includes mature metrics, a signal and a local action.
The demo flags Running Shoes for a landing page test (INR 1,000 CPA), Brand
for a growth test (INR 125 CPA) and New Arrivals for monitoring.
Campaigns with only recent rows are omitted. An empty review returns
`awaiting_mature_data`. Choose a lag that covers your conversion delay.

The default target is INR 300 per conversion. These are illustrative rules.
Review starts at 20 clicks and either three conversions or twice target spend.
Check tracking first for zero conversions. Investigate CPA over target.
Growth tests require five conversions and CPA at or below 80% of target.
Other qualifying campaigns are on target. Verify margins and tracking before
acting. AdPilot never changes an ad account.

### Optional AI review

Configure a provider as described above and append `&use_ai=true` inside
the URL quotes.

One request sends the target, signals and aggregate metrics for up to five
highest-spend flagged campaigns, excluding names and raw rows.
OpenAI requests set `store=false`. No calls occur by default. When `ai_status` is
`completed`, each selected item includes an `ai` hypothesis, experiment and
success check for human review. Local actions remain available for `disabled`,
`no_candidates`, `missing_key` and `unavailable` (provider or output failure).
