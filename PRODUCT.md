# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Small business owners managing their own ads. They need to decide where their advertising budget is being wasted and which changes are worth trying.

## Product Purpose

Help owners find wasted spend, simulate changes and approve an evidence-backed plan. A successful review ends with an informed decision about what to change, why and how to measure the result.

## Positioning

AdPilot is a decision aid for search advertising. It connects performance analysis, budget simulation and a record of actions in one workflow.

## Operating Context

Owners can explore sample reports, upload CSV reports or import Google Ads data. They can review campaign performance and search terms, investigate recommendations, compare budget allocations and track decisions in Action Center.

## Capabilities and Constraints

- Google Ads imports are read-only. Approving a plan in AdPilot does not change a live campaign.
- Budget Lab estimates depend on historical performance and assumptions about diminishing returns. Actual outcomes may differ.
- Local analysis is available without a model key. Gemini and OpenAI support optional AI assistance.
- Saved plans use SQLite. Reports can be exported as PDFs.

## Evidence on Hand

The project owner confirmed the audience and the desired outcome. The repository includes sample campaign and search term reports, automated tests and a dashboard workflow check. These establish how the software behaves. Usability with business owners remains unverified.

## Product Principles

- Trace each recommendation to the spend and results behind it.
- Explain what an owner stands to gain or risk before asking for a decision.
- Keep reported results, simulated outcomes and measured changes distinct.
- Preserve the owner's control over approvals and live campaign changes.
