# Codex Evidence Pack · Per-turn appendix

This appendix supplements the [judge-facing Evidence Pack](CODEX_EVIDENCE.md). It covers the available AdPilot development thread through the request to prepare this appendix, plus the two independent assessments linked to turn 20. Requests and outcome summaries are paraphrased. User steering during a turn is included in that turn's summary.

Timestamps are UTC, shown to the second. Start and finish come from the recorded task events. Durations use the recorded elapsed time rounded to the nearest second. Models and effort come from the matching turn metadata. Token columns show the sum of new usage events attributed to each completed turn, checked against the recorded cumulative change. Input can include cached and reused context. These are model usage counts across calls during a turn, separate from the length of the visible final reply and from AdPilot's runtime API usage.

## Requests, outcomes and capabilities

| Turn | Redacted request | Response summary | Codex capability | Related commits |
| --- | --- | --- | --- | --- |
| 01 | Verify earlier search analyzer and API milestones, then build campaign analytics. | Verified prior commits and shipped campaign totals, daily trends and API coverage. | Repository inspection, code edits, backend tests, Git publishing | [`17133bd`](https://github.com/DevGaykar/AdPilot/commit/17133bd) · [`01a0636`](https://github.com/DevGaykar/AdPilot/commit/01a0636) · [`cd45c3f`](https://github.com/DevGaykar/AdPilot/commit/cd45c3f) |
| 02 | Build AI campaign insights and consolidate milestone commits. | Added opt-in AI recommendations and CPA-based guidance with local rules. | Provider integration, backend tests, Git publishing | [`e8645bd`](https://github.com/DevGaykar/AdPilot/commit/e8645bd) |
| 03 | Build a polished interactive dashboard and test before pushing. | Shipped KPI cards, charts, campaign and search term views, and CSV workflows. | Frontend implementation, browser verification, Git publishing | [`598ee38`](https://github.com/DevGaykar/AdPilot/commit/598ee38) |
| 04 | Confirm the previous handoff was complete. | Acknowledged dashboard delivery and the consolidated-commit cadence. | Chat | — |
| 05 | Recommend the next flagship feature. | Proposed an allocation simulator to explore constrained budget shifts before changing spend. | Codebase inspection, product planning | — |
| 06 | Build the Budget Lab flagship. | Shipped constrained optimization, sliders, projections and optional AI explanation. | Optimization, browser and solver tests, Git publishing | [`3ddf7ab`](https://github.com/DevGaykar/AdPilot/commit/3ddf7ab) |
| 07 | Ask whether Budget Lab needs a model key. | Explained that optimization and projections run locally and AI explanation is optional. | Technical explanation | — |
| 08 | Create a demo spreadsheet for Budget Lab. | Created a synthetic workbook and CSV for trying the flow. Public copies of the original artifacts are unverified. | Synthetic dataset and spreadsheet generation | — |
| 09 | Build the conversational marketing copilot. | Shipped report-backed chat with links into the relevant dashboard sections and Budget Lab. | Frontend and report integration, browser tests, Git publishing | [`02c1769`](https://github.com/DevGaykar/AdPilot/commit/02c1769) |
| 10 | Explain how Copilot works without a model. | Described rule-based intent detection and deterministic calculations, with optional cloud interpretation. | Technical explanation | — |
| 11 | Check whether the challenge allows Gemini free-tier keys. | Reported that the reviewed challenge page did not explicitly prohibit the provider. No organizer confirmation was established. | Web research, rule interpretation | — |
| 12 | Make Gemini the default, retaining OpenAI and local mode. | Added provider selection, fallback behavior and configuration examples. | Provider integration, regression tests, Git publishing | [`970eb89`](https://github.com/DevGaykar/AdPilot/commit/970eb89) |
| 13 | Report a successful Gemini AI Insights run. | Acknowledged the owner's report of a successful call. Credentials and uploaded data are omitted. | Chat and user-reported verification | — |
| 14 | Share Copilot and Budget Lab results for review. | Reviewed the supplied results and reported checking demo figures against the optimizer. User data is omitted. | Output review, numerical spot-check | — |
| 15 | Build Agentic Marketing Copilot 2.0 with usage controls. | Shipped multi-tool planning and evidence-backed review with a persistent usage limit. Reported a live Gemini smoke test. | Provider orchestration, local computation, browser and model checks, Git publishing | [`a5fdb0e`](https://github.com/DevGaykar/AdPilot/commit/a5fdb0e) |
| 16 | Ask which feature should follow Copilot. | Proposed a persistent approval and follow-up workspace. | Product planning | — |
| 17 | Build persistent AI Action Center. | Shipped saved plans, approvals, editable instructions, outcome recording and decision history. | SQLite persistence, workflow tests, Git publishing | [`944e68a`](https://github.com/DevGaykar/AdPilot/commit/944e68a) |
| 18 | Add automated PDF performance reports. | Shipped PDF exports for reports, scenarios and saved plans. | Report generation, PDF text and download tests, Git publishing | [`6809351`](https://github.com/DevGaykar/AdPilot/commit/6809351) |
| 19 | Integrate the Google Ads API. | Shipped read-only import, account verification, date selection and sample mode. Test-account access depends on configuration. | Integration, mocked and sample browser checks, Git publishing | [`f366eec`](https://github.com/DevGaykar/AdPilot/commit/f366eec) |
| 20 | Audit the app and initialize Impeccable and Uncodixfy. Confirm audience, permit two assessors and choose a visual-first showcase workflow. | Recorded the product brief and workflow preference. Independent design and browser reviews identified issues in mobile navigation, purchase-decision context and focus. Native Impeccable detector unavailable. | Structured questions, skills, two subagents, browser inspection | [`528b7d2`](https://github.com/DevGaykar/AdPilot/commit/528b7d2) |
| 21 | Phase 1: establish the visual foundation. | Standardized typography, color, spacing and controls. Documented the shared design system. | Skills, CSS tokens, responsive tests | [`528b7d2`](https://github.com/DevGaykar/AdPilot/commit/528b7d2) |
| 22 | Phase 2: refine shell, toolbar and navigation. | Grouped report controls and imports and added mobile navigation visibility and a keyboard skip link. | Skills, responsive layout, keyboard and browser tests | [`528b7d2`](https://github.com/DevGaykar/AdPilot/commit/528b7d2) |
| 23 | Phase 3: make Overview decision-focused. | Highlighted spend to review, showed provenance, refined charts and added exact daily values. | Skills, chart and dashboard changes, browser tests | [`528b7d2`](https://github.com/DevGaykar/AdPilot/commit/528b7d2) |
| 24 | Phase 4: improve campaign and search-term analytics. | Added labeled filters and row counts, clearer actions and pinned identifiers for horizontal table scrolling. | Skills, table UX, filtering and mobile browser tests | [`528b7d2`](https://github.com/DevGaykar/AdPilot/commit/528b7d2) |
| 25 | Phase 5: improve AI Insights and Copilot. | Separated underlying evidence, next steps and AI assessments with source labels. | Skills, content and interaction design, mocked AI and browser tests | [`528b7d2`](https://github.com/DevGaykar/AdPilot/commit/528b7d2) |
| 26 | Phase 6: refine Budget Lab and Action Center. | Clarified equal-spend comparisons, the selected objective and the test guidance. Improved action review and mobile focus. | Skills, workflow UX, keyboard, PDF and browser tests | [`528b7d2`](https://github.com/DevGaykar/AdPilot/commit/528b7d2) |
| 27 | Phase 7: refine imports, settings and feedback. | Clarified upload and settings actions, progress and errors with consistent dialogs. | Skills, form UX, validation and browser tests | [`528b7d2`](https://github.com/DevGaykar/AdPilot/commit/528b7d2) |
| 28 | Phase 8: audit accessibility and responsiveness. | Fixed navigation overflow at 200% root text size and improved keyboard access and action editor behavior. | Skills, Edge, axe-core, emulated touch and regression tests | [`528b7d2`](https://github.com/DevGaykar/AdPilot/commit/528b7d2) |
| 29 | Re-run the full suite and publish all eight phases in one commit. | Passed backend, optimizer and browser suites and pushed the consolidated UI release. | Regression testing, Git staging and publishing | [`528b7d2`](https://github.com/DevGaykar/AdPilot/commit/528b7d2) |
| 30 | Propose the next challenge milestone. | Recommended connecting a saved budget forecast to measured follow-up results. | Product planning | — |
| 31 | Identify milestones left before submission. | Prioritized Budget Experiments, a reproducible release and submission materials. | Release planning | — |
| 32 | Build Budget Experiments and publish one commit. | Shipped immutable forecast snapshots, comparison warnings, follow-up CSV uploads, decisions and PDF evidence. | API, persistence, browser and PDF regression tests, Git publishing | [`73c609d`](https://github.com/DevGaykar/AdPilot/commit/73c609d) |
| 33 | Share submission requirements and judging weights. | Mapped the remaining work to the owner-provided evidence, repository guidance and runnable release requirements. | Submission planning | — |
| 34 | Create the evidence pack and AGENTS.md and verify a fresh release. | Verified the anonymous clone, locked install and regression suite. Published and smoke-tested the v0.1.0 tag. | Local metadata review, Git history, clean-clone verification and publishing | [`c5d63a4`](https://github.com/DevGaykar/AdPilot/commit/c5d63a4) |
| 35 | Draft the final submission text. | Produced paste-ready project, evidence, repository-guidance and release links. | Submission writing | — |
| 36 | Consider submitting a hosted demo. | Outlined a credential-free public demo with separate workspaces and the runnable release as fallback. | Deployment planning | — |
| 37 | Prepare and deploy a public synthetic demo. | Published isolated visitor storage and tested the experiment and PDF locally. Public deployment remained blocked by account access. | Implementation, two browser contexts, hosting discovery, Git publishing | [`076c899`](https://github.com/DevGaykar/AdPilot/commit/076c899) |
| 38 | Deploy on the free Render plan after connecting the plugin. | Could not access workspace deployment tools. No hosted URL was verified in the record. | Connector discovery, Render documentation review | [`076c899`](https://github.com/DevGaykar/AdPilot/commit/076c899) |
| 39 | Report deploying separately and consider using the release link. | Recommended submitting the verified runnable release. The user-reported deployment was not independently verified in that turn. | Submission advice | — |
| 40 | Verify whether the evidence pack includes per-turn history and usage. | Confirmed the published pack summarized stages and omitted turn transcripts, timestamps and token counts. Recommended a redacted supplement. | Git review, local metadata inspection | [`c5d63a4`](https://github.com/DevGaykar/AdPilot/commit/c5d63a4) |
| 41 | Create a redacted per-turn appendix. | Compiled this appendix. Completion timestamp, final token totals and a resulting commit are unverified at the snapshot boundary. | Metadata reconciliation, Git cross-reference, redacted documentation | — |

Commit links identify the associated artifact. Phases 1–8 map to the same consolidated commit. An em dash indicates a chat or preparation turn with no separate commit identified.

## Turn timing and model usage

| Turn | Started (UTC) | Finished (UTC) | Elapsed | Model | Effort | Input tokens | Output tokens | Total tokens |
| --- | --- | --- | ---: | --- | --- | ---: | ---: | ---: |
| 01 | 2026-12-19 19:26:06 | 2026-12-19 19:28:15 | 129 s | `gpt-6.3-astra` | Low | 184,713 | 2,847 | 187,560 |
| 02 | 2026-12-19 19:30:35 | 2026-12-19 19:33:33 | 178 s | `gpt-6.3-astra` | Low | 310,286 | 3,815 | 314,101 |
| 03 | 2026-12-19 19:36:24 | 2026-12-19 19:45:07 | 523 s | `gpt-6.3-astra` | Low | 1,115,434 | 11,883 | 1,127,317 |
| 04 | 2026-12-25 13:44:23 | 2026-12-25 13:44:27 | 5 s | `gpt-6.3-astra` | Low | 47,488 | 31 | 47,519 |
| 05 | 2026-12-25 13:44:44 | 2026-12-25 13:45:18 | 34 s | `gpt-6.3-astra` | Low | 144,123 | 914 | 145,037 |
| 06 | 2026-12-25 13:47:03 | 2026-12-25 13:51:36 | 273 s | `gpt-6.3-astra` | Medium | 885,325 | 8,137 | 893,462 |
| 07 | 2026-12-25 14:01:09 | 2026-12-25 14:01:15 | 6 s | `gpt-6.3-astra` | Medium | 66,310 | 198 | 66,508 |
| 08 | 2026-12-25 14:02:53 | 2026-12-25 14:04:09 | 77 s | `gpt-6.3-astra` | Medium | 629,853 | 1,923 | 631,776 |
| 09 | 2026-12-25 14:14:33 | 2026-12-25 14:19:31 | 298 s | `gpt-6.3-astra` | Medium | 1,234,959 | 9,055 | 1,244,014 |
| 10 | 2026-12-25 14:26:18 | 2026-12-25 14:26:39 | 22 s | `gpt-6.3-astra` | Medium | 90,905 | 693 | 91,598 |
| 11 | 2026-12-25 14:30:42 | 2026-12-25 14:31:41 | 59 s | `gpt-6.3-astra` | Medium | 655,770 | 1,201 | 656,971 |
| 12 | 2026-12-25 14:36:04 | 2026-12-25 14:40:54 | 290 s | `gpt-6.3-astra` | Medium | 2,112,360 | 6,802 | 2,119,162 |
| 13 | 2026-12-25 15:02:14 | 2026-12-25 15:02:24 | 10 s | `gpt-6.3-astra` | Medium | 113,281 | 279 | 113,560 |
| 14 | 2026-12-25 15:06:09 | 2026-12-25 15:06:51 | 42 s | `gpt-6.3-astra` | Medium | 228,951 | 1,293 | 230,244 |
| 15 | 2026-12-25 15:07:37 | 2026-12-25 15:15:05 | 448 s | `gpt-6.3-astra` | Medium | 3,032,182 | 10,991 | 3,043,173 |
| 16 | 2026-12-25 17:57:05 | 2026-12-25 17:57:27 | 23 s | `gpt-6.3-astra` | Medium | 141,898 | 604 | 142,502 |
| 17 | 2026-12-25 18:08:45 | 2026-12-25 18:16:28 | 463 s | `gpt-6.3-astra` | Medium | 2,987,750 | 13,604 | 3,001,354 |
| 18 | 2026-12-25 19:27:06 | 2026-12-25 19:37:45 | 638 s | `gpt-6.3-astra` | Medium | 6,648,203 | 13,163 | 6,661,366 |
| 19 | 2026-12-25 19:50:46 | 2026-12-25 20:00:20 | 574 s | `gpt-6.3-astra` | Medium | 6,590,856 | 15,434 | 6,606,290 |
| 20 | 2026-12-26 12:41:21 | 2026-12-26 12:47:42 | 381 s | `gpt-6.3-astra` | Medium | 2,759,944 | 6,618 | 2,766,562 |
| 21 | 2026-12-26 12:57:07 | 2026-12-26 13:01:56 | 289 s | `gpt-6.3-astra` | Medium | 1,727,063 | 7,457 | 1,734,520 |
| 22 | 2026-12-26 13:03:38 | 2026-12-26 13:06:06 | 147 s | `gpt-6.2-sol` | Low | 2,981,425 | 3,619 | 2,985,044 |
| 23 | 2026-12-26 13:09:55 | 2026-12-26 13:12:41 | 167 s | `gpt-6.2-sol` | Medium | 2,019,593 | 5,506 | 2,025,099 |
| 24 | 2026-12-26 13:14:17 | 2026-12-26 13:16:06 | 109 s | `gpt-6.2-sol` | Medium | 1,429,147 | 4,002 | 1,433,149 |
| 25 | 2026-12-26 13:19:07 | 2026-12-26 13:21:40 | 153 s | `gpt-6.2-sol` | Medium | 1,758,126 | 4,958 | 1,763,084 |
| 26 | 2026-12-26 13:25:48 | 2026-12-26 13:29:17 | 209 s | `gpt-6.2-sol` | Medium | 4,323,346 | 5,955 | 4,329,301 |
| 27 | 2026-12-26 13:34:25 | 2026-12-26 13:37:24 | 179 s | `gpt-6.2-sol` | Medium | 3,546,199 | 6,109 | 3,552,308 |
| 28 | 2026-12-26 13:44:46 | 2026-12-26 13:48:12 | 206 s | `gpt-6.2-sol` | Medium | 5,156,916 | 6,053 | 5,162,969 |
| 29 | 2026-12-26 13:50:00 | 2026-12-26 13:51:34 | 95 s | `gpt-6.2-sol` | Medium | 3,360,051 | 1,238 | 3,361,289 |
| 30 | 2026-12-26 13:52:23 | 2026-12-26 13:52:31 | 8 s | `gpt-6.2-sol` | Medium | 199,060 | 333 | 199,393 |
| 31 | 2026-12-26 13:55:11 | 2026-12-26 13:55:19 | 8 s | `gpt-6.2-sol` | Medium | 199,416 | 315 | 199,731 |
| 32 | 2026-12-26 14:01:07 | 2026-12-26 14:10:24 | 557 s | `gpt-6.2-sol` | Medium | 11,097,122 | 17,819 | 11,114,941 |
| 33 | 2026-12-26 14:17:45 | 2026-12-26 14:17:57 | 11 s | `gpt-6.2-sol` | Medium | 235,308 | 407 | 235,715 |
| 34 | 2026-12-26 14:23:07 | 2026-12-26 14:27:56 | 289 s | `gpt-6.2-sol` | Medium | 6,569,578 | 8,969 | 6,578,547 |
| 35 | 2026-12-26 14:32:42 | 2026-12-26 14:32:54 | 12 s | `gpt-6.2-sol` | Medium | 259,359 | 495 | 259,854 |
| 36 | 2026-12-26 14:35:08 | 2026-12-26 14:35:14 | 7 s | `gpt-6.2-sol` | Medium | 259,875 | 230 | 260,105 |
| 37 | 2026-12-26 14:36:26 | 2026-12-26 14:41:43 | 317 s | `gpt-6.2-sol` | Medium | 7,056,365 | 7,949 | 7,064,314 |
| 38 | 2026-12-26 14:43:11 | 2026-12-26 14:44:00 | 50 s | `gpt-6.2-sol` | Medium | 2,745,002 | 1,024 | 2,746,026 |
| 39 | 2026-12-26 18:16:38 | 2026-12-26 18:16:51 | 13 s | `gpt-6.2-sol` | Medium | 310,149 | 361 | 310,510 |
| 40 | 2026-12-26 18:19:49 | 2026-12-26 18:20:20 | 31 s | `gpt-6.2-sol` | Medium | 1,247,565 | 923 | 1,248,488 |
| 41 | 2026-12-26 18:22:10 | Unverified | Unverified | `gpt-6.2-sol` | Medium | Unverified | Unverified | Unverified |

## Independent design assessments

These are separate recorded child tasks for turn 20. Their usage is shown independently. A combined parent-plus-assessor total is unverified.

| Assessment | Started (UTC) | Finished (UTC) | Elapsed | Model | Effort | Input tokens | Output tokens | Total tokens |
| --- | --- | --- | ---: | --- | --- | ---: | ---: | ---: |
| Design review | 2026-12-26 12:44:02 | 2026-12-26 12:46:04 | 122 s | `gpt-6.3-astra` | Medium | 509,015 | 2,417 | 511,432 |
| Detector and browser evidence | 2026-12-26 12:44:10 | 2026-12-26 12:46:00 | 109 s | `gpt-6.3-astra` | Medium | 185,957 | 1,421 | 187,378 |

The design review assessed hierarchy, mobile navigation, error recovery and approval workflows. The browser assessment measured the rendered desktop and phone layouts and confirmed the unavailable native detector. Both inspected isolated sample data.

## Coverage and redaction

- The original search-term analyzer and FastAPI work predate the first verified turn. That turn links their Git artifacts. Original requests, replies, model settings, durations and token usage are unverified.
- Separate chats, missing turns and any unavailable runtime-provider usage are unverified. Per-response token attribution is also unverified. The available counts apply to turns.
- The final appendix turn was still open when metadata was collected. Its final response timing and total usage are unverified.
- The appendix excludes credentials, user datasets, local paths, account and session identifiers, raw logs, private reasoning, and tool arguments. It preserves public commit references and summarizes tool capabilities.
