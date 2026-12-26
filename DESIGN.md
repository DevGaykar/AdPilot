# AdPilot visual foundation

Small business owners should be able to read currency, compare outcomes and identify the next action quickly. Keep the report source, period and distinction between actual and estimated figures visible.

## Shared styles

[static/style.css](static/style.css) owns global tokens, navigation, typography, controls, cards and tables. Feature stylesheets own their internal layouts. Keep global selectors and breakpoint changes in the shared file.

| Role | Token | Usage |
| --- | --- | --- |
| Workspace | `--canvas`, `--surface`, `--line` | Pale green-gray canvas, white panels, fine dividers |
| Reading | `--ink`, `--muted` | Main figures and supporting context |
| Action | `--green`, `--green-hover`, `--tint` | Primary actions, links, focus and selected items |
| Summary | `--inverse`, `--inverse-text` | Deep green outcome and decision summaries |
| Feedback | `--warning`, `--danger` and matching `-bg` tokens | Pair status colors with explicit text |
| Data | `--series-1` through `--series-6` | Use the same series order in charts, markers and legends |

## Typography and numbers

Use the locally hosted [Public Sans variable font](static/fonts/public-sans-latin.woff2) from @fontsource-variable/public-sans 6.0.0, distributed under the [SIL Open Font License](static/fonts/OFL.txt). Segoe UI and the system sans-serif cover missing glyphs and fallback rendering.

Body text is 14px at default browser settings. Control labels use 13px and supporting captions use 12px. Section headings use 18px, key figures 30px and page titles 32px on desktop. Use tabular numerals, right-align table values and retain the report's currency and units. Give long figures priority over sparklines.

## Layout and interaction

- Use the 4px spacing scale from `--space-1` through `--space-6`. Use `--inset` for panel padding and `--gutter` between panels so both adapt to the viewport.
- Use `.card` for a distinct group of related tasks. Use dividers within a group. Reserve the large shadow for dialogs.
- Use 6px corners for tags, 8px for controls and 12px for panels. Keep chart dots and the spend ring circular.
- Use a native button with `.primary` for the main action in a group. Keep secondary buttons outlined. Preserve visible keyboard focus, disabled states and reduced-motion preferences.
- At 640px and below, show the six destinations in two rows. Keep wide data tables within their own scroll area.

## Verification

Run `uv run --locked --with playwright python check_dashboard.py` with Microsoft Edge installed. The offline workflow checks font loading, dashboard overflow at ten widths, navigation, imports, reports, simulation, decisions and Copilot. To inspect renders, set `DASHBOARD_SCREENSHOT` and `MOBILE_SCREENSHOT` to local PNG paths before running the check.
