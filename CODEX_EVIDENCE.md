# AdPilot · Codex Evidence Pack

AdPilot helps a small business owner turn a search ads report into a budget decision they can measure. The judge workflow runs locally with synthetic data and takes an owner from reviewing flagged spend to saving a forecast, uploading follow-up results and recording a decision. Start with the [runnable release and setup](README.md#runnable-release) and the [Budget Experiments walkthrough](README.md#demo-a-budget-experiment).

The [redacted per-turn appendix](CODEX_TURN_APPENDIX.md) records UTC timestamps, request and response summaries, Codex capabilities, model and effort settings, token usage, and related commits for the available thread. It also covers the two independent design assessments and the public-demo work after `v0.1.0`.

## Lifecycle evidence

| Stage | Codex capability and why it fit | Outcome and evidence |
| --- | --- | --- |
| Problem definition | The owner chose small business owners managing their own ads as the primary audience and confirmed the desired outcome through a structured Codex question. | [Product brief](PRODUCT.md) captures the audience, the decision workflow and the read-only boundary. [Initial audit](https://github.com/DevGaykar/AdPilot/commit/17133bd) shows the original conversion-delay and spend-review problem. |
| API and analytics | Repository inspection, targeted edits and repeatable tests turned a CLI audit into reusable FastAPI endpoints and campaign metrics. | [FastAPI foundation](https://github.com/DevGaykar/AdPilot/commit/01a0636) · [Campaign analytics](https://github.com/DevGaykar/AdPilot/commit/cd45c3f) · [API tests](test_api.py) |
| Dashboard and budget simulation | Codex worked across Python and browser code. Numerical tests compare the allocation solver with exhaustive small cases and check budget conservation, locked rows and manual adjustment. | [Dashboard](https://github.com/DevGaykar/AdPilot/commit/598ee38) · [Budget Lab](https://github.com/DevGaykar/AdPilot/commit/3ddf7ab) · [Optimizer tests](test_optimizer.js) |
| AI design and evaluation | Structured provider calls interpret or review report evidence. Deterministic code supplies the figures, and tests exercise provider failures, quota handling and local fallback. | [Initial recommendations](https://github.com/DevGaykar/AdPilot/commit/e8645bd) · [Copilot](https://github.com/DevGaykar/AdPilot/commit/02c1769) · [Provider routing](https://github.com/DevGaykar/AdPilot/commit/970eb89) · [Multi-tool Copilot](https://github.com/DevGaykar/AdPilot/commit/a5fdb0e) · [Agent tests](test_agent.py) |
| Persistence and reporting | Codex retained SQLite-backed decisions and used unit and browser tests to verify plan state, PDF content and imports. | [Action Center](https://github.com/DevGaykar/AdPilot/commit/944e68a) · [PDF reports](https://github.com/DevGaykar/AdPilot/commit/6809351) · [Read-only Google Ads import](https://github.com/DevGaykar/AdPilot/commit/f366eec) |
| UI review and iteration | Impeccable and Uncodixfy guided the audit and eight redesign phases. Two isolated assessments reviewed design and browser behavior independently during the initial audit. Playwright and axe-core supplied rendered checks when Impeccable's native detector was unavailable. | [Design conventions](DESIGN.md) · [Consolidated redesign](https://github.com/DevGaykar/AdPilot/commit/528b7d2) · [Browser checks](check_dashboard.py) |
| Measured experiments | Codex connected the exact Budget Lab allocation to the existing approval lifecycle and tested stale updates, immature follow-ups, persistence, and PDF export. | [Budget Experiments](https://github.com/DevGaykar/AdPilot/commit/73c609d) · [Persistence tests](test_actions.py) · [Synthetic follow-up CSV](demo_experiment_followup.csv) |
| Release | An unauthenticated GitHub clone and a new virtual environment exercise the locked setup. Local automated tests, a browser walkthrough and a health check cover the runnable release. | [Release verification](#release-verification) · [Repository guidance](AGENTS.md) |

### Two decisions visible in the code

- **Keep budget estimates separate from observed outcomes.** The initial design audit found that Action Center saved a report while Budget Lab held the allocation separately. The experiment implementation now saves allocations and independently computes the forecast from the baseline report. On follow-up it matches campaign names, enforces the saved conversion lag, and flags coverage, spend and window differences. See [forecast and follow-up rules](experiments.py) and the [end-to-end experiment check](check_dashboard.py).
- **Test enlarged text through a real browser.** The existing mobile checks passed while a 768px viewport at 200% root text size still overflowed. The redesigned navigation now wraps, and the browser suite checks that all destinations fit and Action Center remains in view. See [navigation CSS](static/style.css) and the [enlarged-navigation regression](check_dashboard.py).

## Codex model and reasoning-effort record

These are the recorded Codex desktop turn settings for the development work. They were transcribed from local session metadata and matched to the corresponding user requests. Release evidence below is independently reproducible from the repository. The table omits raw transcripts and session identifiers.

| Work covered | Codex model | Reasoning effort | Work boundary |
| --- | --- | --- | --- |
| Initial search-term audit and FastAPI milestones completed before the recorded handoff | Unverified | Unverified | Commit history establishes the outputs. |
| Campaign analytics, AI insights and first interactive dashboard | `gpt-6.3-astra` | Low | Existing backend and dashboard increments with focused verification. |
| Budget Lab, conversational Copilot, provider routing, Copilot 2.0, Action Center, PDFs and Google Ads | `gpt-6.3-astra` | Medium | Changes crossing numerical logic, providers, persistence, or UI and API boundaries. |
| Initial design assessment and Phase 1 visual foundation | `gpt-6.3-astra` | Medium | Product brief, design system, responsive foundation and independent assessment. Separate assessor settings are recorded in the appendix. |
| Phase 2 application shell and navigation | `gpt-6.2-sol` | Low | Shell, toolbar, navigation and keyboard entry point. |
| Phases 3–8, consolidated UI release, Budget Experiments, and submission readiness | `gpt-6.2-sol` | Medium | Decision-focused screens, cross-feature forecast persistence, browser QA and release reproduction. |

The work was divided into user-approved milestones with tests before each consolidated release. The effort column records actual settings. Work descriptions explain the scope they accompanied, without inferring a reason for historical model switches from commit messages.

AdPilot's **runtime** AI settings are documented separately in [Choose an AI provider](README.md#choose-an-ai-provider). Gemini, optional OpenAI, and local analysis inside AdPilot are independent of the Codex settings in this table.

## Release verification

The runtime under test is pinned by the [Budget Experiments commit](https://github.com/DevGaykar/AdPilot/commit/73c609d). The submission release adds the evidence, agent guidance, and run instructions.

| Check | Reproduction | Recorded result |
| --- | --- | --- |
| Public access and clean setup | Clone from GitHub with credential prompts disabled. Start with no `.env`, existing virtual environment, or databases. Install with `uv sync --locked`. | Unauthenticated clone succeeded at `73c609d`. Locked install succeeded with uv's copy mode after Windows rejected cache hardlinks. |
| Service startup | Start Uvicorn on loopback. Request `/health`, the dashboard root and `/api/v1/provider` with `AI_PROVIDER=local`. | Health responded OK, the dashboard served, and the API reported local mode. |
| Backend and optimizer | Run `uv run --locked python -m unittest` and `node --test test_optimizer.js`. | 47 backend tests and 3 optimizer tests passed. |
| Browser and PDFs | Run `uv run --locked --with playwright python check_dashboard.py` with Edge. | Import, upload, settings, provider fallback, budget experiments, reload and PDF text checks passed. |

Verification ran on Windows with Python 3.14.7, uv 0.12.19, Node.js 24.19.0 and headless Microsoft Edge. The browser suite used sample data and mocked cloud responses. The release is intended for local use and does not require an ad account, model key or hosted service.
