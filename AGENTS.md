# Working on AdPilot

AdPilot helps small business owners review search ad spend, simulate budget changes and record the results of experiments. Start with [PRODUCT.md](PRODUCT.md) for the product goals and [DESIGN.md](DESIGN.md) for the interface conventions.

## Run and test

- Use Python 3.11 or later, uv, and the checked-in `uv.lock`. Start with `uv sync --locked`, then run `uv run --locked uvicorn main:app --host 127.0.0.1 --port 8000`.
- Run `uv run --locked python -m unittest` for backend tests and `node --test test_optimizer.js` with Node.js 22 or later for allocation tests.
- Run `uv run --locked --with playwright python check_dashboard.py` with Microsoft Edge installed. It uses a loopback server, a temporary action database, and sample or mocked external data.
- Verify the relevant workflow before committing. Keep a milestone in one meaningful commit when requested, and push only when asked.

## Code map

| Area | Entry points |
| --- | --- |
| FastAPI and CSV inputs | `main.py`, `audit.py`, `campaigns.py` |
| Dashboard and shared styles | `static/index.html`, `static/app.js`, `static/style.css` |
| Budget Lab and experiments | `static/optimizer.js`, `static/simulator.js`, `experiments.py` |
| Saved plans and decision history | `actions.py`, `static/actions.js` |
| Copilot and AI providers | `agent.py`, `copilot.py`, `static/copilot.js`, `providers.py`, `usage.py` |
| Google Ads import and PDFs | `google_ads.py`, `connect_ads.py`, `reports.py`, `export_reports.py` |

## Behavior to preserve

- Apply the conversion lag to eligible data. Keep reported results, forecasts, and observed follow-up results identifiable throughout the UI and exports.
- Keep scenarios balanced at the requested whole-INR total. Preserve allocation limits and validate saved allocations against the underlying report.
- Keep saved forecasts immutable. Preserve optimistic version checks and append decision events instead of editing history.
- Keep Google Ads read-only and cloud AI opt-in where the UI already requires it. Preserve the local path that works without API credentials.
- Use synthetic fixtures in tests, screenshots, and demos. Keep credentials, customer CSVs, OAuth configuration, and local databases out of Git.
- Use localhost for this single-user build. It has no authentication boundary for a shared public deployment.
