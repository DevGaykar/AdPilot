const $ = (id) => document.getElementById(id);
const paths = {
  download: "M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5",
  check: "M9 6h12M9 17h12M2 5l2 2 3-4M2 16l2 2 3-4",
  grid: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  bars: "M4 20V10h3v10z M11 20V4h3v16z M18 20V8h3v12z",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M15 15l6 6",
  spark: "M10 4Q11 12 19 13Q11 14 10 22Q9 14 1 13Q9 12 10 4Z M19 2v6m-3-3h6",
  settings:
    "M3 6h5m4 0h9M3 17h10m4 0h4 M12 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0 M17 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
  calendar: "M3 5h18v16H3z M3 10h18 M8 3v4m8-4v4",
  upload: "M12 16V3m-5 5 5-5 5 5M4 15v6h16v-6",
  money: "M6 4h13M6 9h13M6 4h4a5 5 0 0 1 0 10H6l8 7",
  click: "M7 7l14 6-6 2-2 6z M3 3l1 1m5-3v2M1 9h2",
  goal: "M21 12a9 9 0 1 1-9-9 M16 12a4 4 0 1 1-4-4 M12 12l9-9m-1 1v4h-4V4z",
  trend: "M2 18l7-7 4 4 8-10m-7 0h7v7",
};
const icon = (name) =>
  `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`;
document
  .querySelectorAll("[data-icon]")
  .forEach((el) => el.insertAdjacentHTML("afterbegin", icon(el.dataset.icon)));
const escapeText = (s) =>
  String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
const colors = Array.from({ length: 6 }, (_, i) => `var(--series-${i + 1})`);
const num = (n) =>
  n == null
    ? "—"
    : Number(n).toLocaleString("en-IN", { maximumFractionDigits: 2 });
const money = (n) => (n == null ? "—" : "₹" + num(n));
const multiple = (n) => (n == null ? "—" : Number(n).toFixed(2) + "×");
const metrics = [
  ["cost_inr", "Total spend", money],
  ["clicks", "Clicks", num],
  ["conversions", "Conversions", num],
  ["roas", "ROAS", multiple],
];
const pages = {
  actions: [
    "Action Center",
    "Review changes, record decisions and measure results. No changes are sent to ad accounts.",
  ],
  budget: [
    "Budget simulator",
    "Explore a new allocation before changing spend. No ad accounts are modified.",
  ],
  overview: [
    "Overview",
    "Track spend, conversions and return across your campaigns.",
  ],
  campaigns: ["Campaigns", "Compare performance across all reported days."],
  terms: [
    "Search terms",
    "Review search intent after allowing time for conversions.",
  ],
  insights: [
    "AI insights",
    "Review mature campaign results against your target CPA.",
  ],
};
const dialog = $("report-dialog");
let page,
  chartMetric = 0,
  state = {},
  uploading = false,
  applyingReport = false;

function demoFile() {
  const rows = [
    "day,campaign,impressions,clicks,cost_inr,conversions,conversion_value_inr",
  ];
  const spend = [
    1950, 2600, 2340, 3200, 2900, 3560, 3150, 2800, 3580, 4210, 3700, 4490,
    4070, 4940,
  ];
  const names = [
    "Running Shoes",
    "Brand Search",
    "Casual Sneakers",
    "Retargeting",
  ];
  spend.forEach((v, i) =>
    names.forEach((name, j) => {
      const cost = Math.round(
        v * [0.4, 0.27, 0.2, 0.13][j] + Math.sin(i + j) * 90,
      );
      const clicks = Math.round(cost / (8 + j * 2 + Math.sin(i * 2 + j) * 2));
      const sales = Math.round(
        cost / [460, 135, 260, 850][j] + Math.cos(i + j) * 0.7,
      );
      rows.push(
        [
          `2026-12-${String(i + 1).padStart(2, "0")}`,
          name,
          clicks * (16 + j),
          clicks,
          cost,
          sales,
          sales * (900 + 100 * j),
        ].join(","),
      );
    }),
  );
  return new File([rows.join("\n")], "campaigns.csv");
}
async function post(path, config, ai = false) {
  const { file, as_of, target, lag } = config;
  const body = new FormData();
  body.append("file", file);
  const res = await fetch(
    "/api/v1/" +
      path +
      "?" +
      new URLSearchParams({ as_of, target, lag, use_ai: ai }),
    { method: "POST", body },
  );
  if (!res.ok) {
    const detail = (await res.json()).detail;
    throw Error(
      typeof detail === "string" ? detail : "Check the cutoff, CPA and lag.",
    );
  }
  return res.json();
}
async function load(kind, config) {
  if (!config) {
    let file = demoFile();
    if (kind === "terms" || publicDemo) {
      const res = await fetch("/samples/" + kind);
      if (!res.ok) throw Error("Could not load the demo report.");
      file = new File([await res.blob()], kind === "terms" ? "demo.csv" : "campaigns.csv");
    }
    config = {
      file,
      as_of: kind === "terms" ? "2026-12-19" : "2026-12-21",
      target: 300,
      lag: 7,
      demo: true,
    };
  }
  const data = await post(kind === "terms" ? "analyze" : "campaigns", config);
  state[kind] = { ...config, data };
  document.dispatchEvent(new Event("reportloaded"));
}
let actionSource = "campaigns";
const currentKind = () =>
  page === "actions" ? actionSource : page === "terms" ? "terms" : "campaigns";
function fields() {
  const c = state[$("kind").value];
  $("cutoff").value = uploading
    ? new Date().toISOString().slice(0, 10)
    : c.as_of;
  $("target").value = c.target;
  $("lag").value = c.lag;
  $("sample").href = "/samples/" + $("kind").value;
}
function openForm(upload) {
  uploading = upload;
  $("kind").value = currentKind();
  $("dialogTitle").textContent = upload ? "Upload CSV" : "Report settings";
  $("dialog-intro").textContent = upload
    ? "Replace the selected report in this tab. Saved action plans stay intact."
    : "Adjust how the selected report is analyzed.";
  $("submit").textContent = upload ? "Upload and analyze" : "Save settings";
  $("picker").hidden = !upload;
  $("file").required = upload;
  $("file").value = "";
  $("error").textContent = "";
  $("form-progress").textContent = "";
  fields();
  dialog.showModal();
}
$("kind").onchange = fields;
$("upload").onclick = () => openForm(true);
$("settings").onclick = $("date").onclick = () => openForm(false);
$("close").onclick = () => dialog.close();
dialog.addEventListener("cancel", (event) => {
  if (applyingReport) event.preventDefault();
});
function reportFeedback(message, type = "success") {
  const status = $("status");
  status.dataset.state = type;
  status.textContent = message;
}
async function apply(reset) {
  if (applyingReport) return;
  const form = $("form");
  const trigger = document.activeElement;
  const kind = $("kind").value;
  const old = state[kind];
  const file = uploading ? $("file").files[0] : old.file;
  const autoPDF = $("auto-pdf").checked;
  applyingReport = true;
  $("error").textContent = "";
  $("form-progress").textContent = reset ? "Restoring the demo…" : uploading ? "Analyzing the CSV…" : "Updating the report…";
  const controls = [...form.elements].filter((control) => !control.disabled);
  controls.forEach((control) => { control.disabled = true; });
  try {
    if (!reset && (!file || file.size > 2000000))
      throw Error("Choose a UTF-8 CSV file up to 2 MB.");
    await load(
      kind,
      reset
        ? null
        : {
            file,
            demo: !uploading && old.demo,
            ads: uploading ? undefined : old.ads,
            as_of: $("cutoff").value,
            target: $("target").value,
            lag: $("lag").value,
          },
    );
    dialog.close();
    const report = kind === "terms" ? "Search terms" : "Campaign performance";
    if (!reset && uploading && autoPDF) downloadReport(kind, false);
    else reportFeedback(reset ? `${report} demo restored.` : uploading
      ? `${report} report uploaded.`
      : `${report} settings saved.`);
    if (page === "actions") actionSource = kind;
    if (kind !== currentKind())
      location.hash = kind === "terms" ? "terms" : "overview";
    else render();
  } catch (e) {
    $("error").textContent = e.message;
    $("error").focus();
  } finally {
    controls.forEach((control) => { control.disabled = false; });
    $("form-progress").textContent = "";
    applyingReport = false;
    if (dialog.open && !$("error").textContent) trigger?.focus();
  }
}
$("form").onsubmit = (e) => {
  e.preventDefault();
  apply(false);
};
$("reset").onclick = () => apply(true);

function reportSource(report) {
  if (report.demo) return "Demo data";
  if (report.ads) return report.ads.sample ? "Sample Ads" : "Google Ads";
  return report.file.name;
}
function reportDate(report) {
  return new Date(report.as_of).toLocaleDateString("en-GB", { timeZone: "UTC" });
}
function spendReview(report) {
  const { data, empty, lag } = report;
  const flagged = data.terms.filter((term) => term.action === "Review intent").length;
  const description = empty
    ? "This import returned no visible search terms."
    : flagged
      ? `${flagged} ${flagged === 1 ? "term met" : "terms met"} the review thresholds with no recorded conversions. Check search intent before making changes.`
      : "No search terms met the review thresholds.";
  return `<section class="spend-review ${flagged ? "has-review" : ""}" aria-labelledby="spend-review-title">
    <div class="row review-heading">
      <h2 id="spend-review-title">Spend to review</h2>
      <strong class="value">${empty ? "Unavailable" : money(data.review_inr)}</strong>
    </div>
    <div class="row review-details">
      <div>
        <p class="review-source">Search terms · ${escapeText(reportSource(report))} · As of ${reportDate(report)} · ${escapeText(lag)}-day conversion lag</p>
        <p>${description}</p>
      </div>
      <a href="#terms">${flagged ? "Review search terms" : "Open search terms"} →</a>
    </div>
  </section>`;
}
function campaignMetrics(data) {
  return `<section class="card campaign-metrics" aria-labelledby="campaign-metrics-title">
    <div class="row">
      <h2 id="campaign-metrics-title">Campaign totals</h2>
      <span class="metric-period">All reported days</span>
    </div>
    <dl class="cards">
      ${metrics.map(([key, label, fmt]) => `<div class="kpi"><dt>${label}</dt><dd class="value">${fmt(data.totals[key])}</dd></div>`).join("")}
    </dl>
  </section>`;
}
function charts(data) {
  const list = data.campaigns.slice(0, 5);
  if (data.campaigns.length > 5)
    list.push({
      campaign: "Other",
      cost_inr: data.campaigns
        .slice(5)
        .reduce((s, c) => s + Number(c.cost_inr), 0),
    });
  const total = Number(data.totals.cost_inr);
  return `<div class="charts">
    <section class="card trend">
      <div class="row"><h2>Performance trend</h2>
        <select aria-label="Trend metric" id="metric">${metrics.map((m, i) => `<option value="${i}" ${i === chartMetric ? "selected" : ""}>${m[1]}</option>`).join("")}</select>
      </div>
      <div class="plot"><svg id="graph" role="img"></svg><span id="tip" hidden></span></div>
      <details class="daily-details">
        <summary>View daily values</summary>
        <div class="scroll" id="daily-values" role="region" aria-label="Daily chart values" tabindex="0"></div>
      </details>
    </section>
    <section class="card">
      <h2>Spend by campaign</h2>
      <ul class="spend-breakdown">${list.map((c, i) => {
        const share = total > 0 ? (100 * Number(c.cost_inr)) / total : 0;
        return `<li>
          <div class="row"><span>${escapeText(c.campaign)}</span><strong>${money(c.cost_inr)}</strong></div>
          <div class="spend-share">
            <div class="spend-track" aria-hidden="true"><span style="width:${share}%;background:${colors[i]}"></span></div>
            <small>${total > 0 ? num(share) + "%" : "—"}</small>
          </div>
        </li>`;
      }).join("")}</ul>
    </section>
  </div>`;
}
function dailyValues(data) {
  const [key, label, fmt] = metrics[chartMetric];
  $("daily-values").innerHTML = `<table aria-label="${label} by reported day">
    <thead><tr><th scope="col">Date</th><th scope="col">${label}</th></tr></thead>
    <tbody>${data.daily.map((day) => `<tr><th scope="row">${escapeText(day.day)}</th><td>${fmt(day[key])}</td></tr>`).join("")}</tbody>
  </table>`;
}
function plot() {
  const svg = $("graph");
  if (!svg) return;
  const [key, label, fmt] = metrics[chartMetric],
    days = state.campaigns.data.daily;
  const w = svg.clientWidth - 12,
    h = svg.clientHeight - 32,
    left = 62;
  const top = Math.max(1, ...days.map((d) => Number(d[key])));
  const step = 10 ** Math.floor(Math.log10(top / 4)) / 4;
  const max = Math.ceil(top / 4 / step) * step * 4;
  const points = days.map((d, i) => [
    days.length === 1
      ? (left + w) / 2
      : left + (i * (w - left)) / (days.length - 1),
    h - ((h - 10) * d[key]) / max,
  ]);
  const short = new Intl.NumberFormat("en", {
    notation: "compact",
    maximumFractionDigits: 1,
  });
  let html = "";
  for (let i = 0; i <= 4; i++) {
    const y = h - ((h - 10) * i) / 4;
    html += `<path stroke="var(--line)" stroke-dasharray="4 4" d="M${left} ${y}H${w}"/><text x="${left - 10}" y="${y + 4}" text-anchor="end">${key === "cost_inr" ? "₹" : ""}${short.format((max * i) / 4)}${key === "roas" ? "×" : ""}</text>`;
  }
  const stride = Math.ceil(
    days.length / Math.max(2, Math.floor((w - left) / 72)),
  );
  let segment = [];
  points.forEach(([x, y], i) => {
    if (i % stride === 0)
      html += `<text text-anchor="middle" x="${Math.min(x, w - 10)}" y="${h + 24}">${new Date(days[i].day).toLocaleDateString("en-GB", { month: "short", day: "numeric", timeZone: "UTC" })}</text>`;
    if (days[i][key] != null) segment.push([x, y]);
    if ((days[i][key] == null || i === days.length - 1) && segment.length) {
      html +=
        segment.length === 1
          ? `<circle cx="${segment[0][0]}" cy="${segment[0][1]}" r="5" fill="${colors[chartMetric]}"/>`
          : `<polyline points="${segment.map((point) => point.join(",")).join(" ")}" fill="none" stroke="${colors[chartMetric]}" stroke-width="2.5" stroke-linejoin="round"/>`;
      segment = [];
    }
  });
  svg.innerHTML =
    html +
    '<circle id="marker" r="5" fill="' +
    colors[chartMetric] +
    '" stroke="white" stroke-width="2" visibility="hidden"/>';
  svg.setAttribute("aria-label", label + " by reported day");
  $("tip").hidden = true;
  svg.onpointermove = (e) => {
    const x = e.clientX - svg.getBoundingClientRect().left;
    const i = Math.max(
      0,
      Math.min(
        days.length - 1,
        Math.round(((x - left) / (w - left)) * (days.length - 1)),
      ),
    );
    $("tip").textContent = days[i].day + " · " + fmt(days[i][key]);
    $("tip").hidden = false;
    $("tip").style.left =
      Math.max(0, Math.min(w - $("tip").offsetWidth, x + 8)) + "px";
    $("marker").setAttribute("cx", points[i][0]);
    $("marker").setAttribute("cy", points[i][1]);
    $("marker").setAttribute(
      "visibility",
      days[i][key] == null ? "hidden" : "visible",
    );
  };
  svg.onpointerleave = () => {
    $("tip").hidden = true;
    $("marker").setAttribute("visibility", "hidden");
  };
}
window.addEventListener("resize", plot);
const dot = (i) =>
  `<span class="dot" style="background:${colors[Math.min(i, 5)]}"></span>`;
function table(title, controls, headers, rows, overview = false) {
  return `<section class="card table ${overview ? "" : "analytics-table"}" aria-labelledby="report-table-title">
    <div class="row">
      <h2 id="report-table-title">${title}</h2>
      ${overview ? '<a href="#campaigns">View all →</a>' : ""}
    </div>
    ${controls}
    <div class="scroll" role="region" aria-label="Scrollable report table" tabindex="0">
      <table aria-labelledby="report-table-title">
        <thead><tr>${headers.map((label) => `<th scope="col">${label}</th>`).join("")}</tr></thead>
        <tbody id="report-table-rows">${rows.map(({ cells, action = "" }) => `<tr data-action="${escapeText(action).replaceAll('"', "&quot;")}">
          <th scope="row">${cells[0]}</th>${cells.slice(1).map((cell) => `<td>${cell}</td>`).join("")}
        </tr>`).join("")}</tbody>
      </table>
    </div>
    ${overview ? "" : '<p class="table-empty" hidden>No rows match. Clear the filters or try another search.</p>'}
  </section>`;
}

function tableFilters(label, placeholder, actions = []) {
  return `<div class="table-controls">
    <label for="filter">${label}
      <input type="search" id="filter" placeholder="${placeholder}" aria-controls="report-table-rows">
    </label>
    ${actions.length ? `<label for="action-filter">Action
      <select id="action-filter"><option value="">All actions</option>${actions.map((action) => `<option>${escapeText(action)}</option>`).join("")}</select>
    </label>` : ""}
    <button type="button" id="clear-filter" disabled>Clear filters</button>
    <span id="filter-count" role="status"></span>
  </div>
  <p class="table-scroll-note">Scroll sideways to see more columns.</p>`;
}

function campaigns(data, overview) {
  return table(
    "Campaign performance",
    overview ? "" : tableFilters("Search campaigns", "Campaign name"),
    ["Campaign", "Spend", "Clicks", "CTR", "Conversions", "CPA", "ROAS"],
    (data.campaigns ?? []).slice(0, overview ? 4 : undefined).map((c, i) => ({
      cells: [
        `<div class="legend">${dot(i)}${escapeText(c.campaign)}</div>`,
        money(c.cost_inr),
        num(c.clicks),
        c.ctr_pct == null ? "—" : num(c.ctr_pct) + "%",
        num(c.conversions),
        money(c.cpa_inr),
        multiple(c.roas),
      ],
    })),
    overview,
  );
}

function terms(data) {
  const actions = [...new Set(data.terms.map((term) => term.action))].sort();
  return table(
    "Spend to review · " + money(data.review_inr),
    '<p class="table-context">Eligible spend and clicks exclude recent activity within the conversion lag.</p>' +
      tableFilters("Search terms or campaigns", "Term or campaign name", actions),
    [
      "Search term",
      "Action",
      "Campaign",
      "Eligible spend",
      "Total spend",
      "Eligible clicks",
      "Conversions",
    ],
    data.terms.map((term) => ({
      action: term.action,
      cells: [
        escapeText(term.search_term),
        `<span class="badge ${term.action === "Review intent" ? "warn" : ""}">${escapeText(term.action)}</span>`,
        escapeText(term.campaign),
        money(term.mature),
        money(term.cost),
        num(term.clicks),
        num(term.sales),
      ],
    })),
  );
}

function bindTableFilters() {
  const input = $("filter");
  if (!input) return;
  const panel = input.closest(".table");
  const action = $("action-filter");
  const clear = $("clear-filter");
  const rows = [...panel.querySelectorAll("tbody tr")].map((row) => ({
    row,
    name: row.cells[0].textContent.toLowerCase(),
    campaign: action ? row.cells[2].textContent.toLowerCase() : "",
  }));
  const update = () => {
    const query = input.value.toLowerCase().trim();
    const selected = action?.value;
    let count = 0;
    for (const { row, name, campaign } of rows) {
      row.hidden = !(name.includes(query) || campaign.includes(query)) ||
        Boolean(selected && row.dataset.action !== selected);
      if (!row.hidden) count++;
    }
    clear.disabled = !input.value && !selected;
    $("filter-count").textContent = `${num(count)} of ${num(rows.length)} rows`;
    panel.querySelector(".table-empty").hidden = count > 0;
  };
  input.addEventListener("input", update);
  action?.addEventListener("change", update);
  clear.addEventListener("click", () => {
    input.value = "";
    if (action) action.value = "";
    input.focus();
    update();
  });
  update();
}

const insightSignals = {
  no_conversions: "No conversions",
  above_target: "CPA above target",
  growth_test: "Growth test",
  on_target: "On target",
  monitor: "Needs more data",
};
const reviewPriority = (signal) => signal === "no_conversions" || signal === "above_target";

function insightCard({ metrics, signal, action, ai }, target) {
  return `<section class="card insight-card">
    <div class="row"><h3>${escapeText(metrics.campaign)}</h3>
      <span class="badge ${reviewPriority(signal) ? "warn" : ""}">${insightSignals[signal]}</span>
    </div>
    <dl class="insight-evidence">
      <div><dt>Eligible spend</dt><dd>${money(metrics.cost_inr)}</dd></div>
      <div><dt>Conversions</dt><dd>${num(metrics.conversions)}</dd></div>
      <div><dt>CPA / target</dt><dd>${money(metrics.cpa_inr)} / ${money(target)}</dd></div>
    </dl>
    <div class="insight-next"><h4>What to do next</h4><p>${escapeText(action)}</p></div>
    ${ai ? `<div class="insight-ai">
      <h4>AI review</h4>
      <dl class="advice-details">
        <div><dt>Possible explanation</dt><dd>${escapeText(ai.hypothesis)}</dd></div>
        <div><dt>Experiment to try</dt><dd>${escapeText(ai.experiment)}</dd></div>
        <div><dt>How to measure success</dt><dd>${escapeText(ai.success_check)}</dd></div>
      </dl>
    </div>` : ""}
  </section>`;
}

function insights(c) {
  const host = $("review");
  host.innerHTML = `<section class="card insights-overview">
    <div class="row">
      <div><h2>Campaign recommendations</h2><p id="insight-status" role="status">Preparing recommendations…</p></div>
      <button class="primary" id="generate" hidden>${icon("spark")} Generate AI insights</button>
    </div>
    <p>Eligible results allow ${escapeText(c.lag)} days for conversions. Target CPA is the amount you aim to spend per conversion.</p>
    ${aiName ? `<p class="insight-disclosure">Optional review sends unnamed metrics for up to five flagged campaigns to ${aiName}. ${aiNotice} Review suggestions before acting.</p>` : ""}
    <button id="retry-insights" hidden>Retry loading recommendations</button>
  </section>
  <div class="reviews" id="insight-list" aria-busy="true"></div>`;
  const status = host.querySelector("#insight-status");
  const list = host.querySelector("#insight-list");
  const generate = host.querySelector("#generate");
  const retry = host.querySelector("#retry-insights");

  async function refresh(ai = false) {
    generate.disabled = true;
    retry.hidden = true;
    list.setAttribute("aria-busy", "true");
    status.textContent = ai ? `Requesting review from ${aiName}…` : "Preparing recommendations…";
    try {
      const result = ai || !c.review ? await post("campaigns/insights", c, ai) : c.review;
      c.review = result;
      const recommendations = result.recommendations;
      const reviewCount = recommendations.filter(({ signal }) => reviewPriority(signal)).length;
      const summary = `${num(reviewCount)} of ${num(recommendations.length)} campaigns flagged for review`;
      const messages = {
        disabled: "Recommendations from your report.",
        missing_key: aiName + " key missing. Showing recommendations from your report.",
        unavailable: "AI unavailable. Showing recommendations from your report.",
        completed: "AI review complete.",
        awaiting_mature_data: "No data has passed the conversion lag. Check your report cutoff and lag.",
        no_candidates: "No campaigns qualify for AI review.",
      };
      status.textContent = recommendations.length
        ? `${summary}. ${messages[result.ai_status]}`
        : messages[result.ai_status];
      list.innerHTML = [...recommendations]
        .sort((a, b) => Number(reviewPriority(b.signal)) - Number(reviewPriority(a.signal)))
        .map((item) => insightCard(item, result.target_cpa_inr))
        .join("");
      generate.hidden = !aiName;
    } catch (error) {
      status.textContent = error.message;
      retry.hidden = ai;
    } finally {
      generate.disabled = false;
      list.setAttribute("aria-busy", "false");
    }
  }
  generate.onclick = () => refresh(true);
  retry.onclick = () => refresh();
  refresh();
}
function render() {
  const hash = location.hash.slice(1);
  page = Object.hasOwn(pages, hash) ? hash : "overview";
  const c = state[currentKind()];
  if (!c) return;
  $("ask").disabled = false;
  $("ads-open").disabled = false;
  showAdsSource(c);
  $("pdf-report").hidden = page === "actions" || !!c.empty;
  $("pdf-report").textContent =
    page === "budget" ? "Scenario PDF" : "Export PDF";
  $("pdf-report").insertAdjacentHTML("afterbegin", icon("download"));
  $("source").hidden = $("date").hidden = page === "actions";
  document
    .querySelectorAll("nav a")
    .forEach((a) => {
      const active = a.hash === "#" + page;
      a.classList.toggle("active", active);
      if (active) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
  document.querySelector("h1").textContent = pages[page][0];
  $("subtitle").textContent =
    pages[page][1] +
    (["terms", "insights"].includes(page)
      ? ` Target ${money(c.target)} · ${c.lag}-day lag.`
      : "");
  $("source").textContent = reportSource(c);
  $("date").innerHTML = icon("calendar") + "As of " + reportDate(c);
  const data = c.data;
  $("content").innerHTML =
    page === "overview"
      ? spendReview(state.terms) + (c.empty
          ? '<p class="card">No campaign rows were returned for this period.</p>'
          : campaignMetrics(data) + charts(data) + campaigns(data, true))
      : page === "campaigns"
        ? campaigns(data, false)
        : page === "terms"
          ? c.empty
            ? '<div class="card">Google returned no visible search terms for this period. Choose a longer period or upload a search term CSV.</div>'
            : terms(data)
          : '<div id="review"></div>';
  if (page === "insights") insights(c);
  if (page === "budget") simulator(c);
  if (page === "actions") actionCenter();
  if ($("metric")) {
    $("metric").onchange = (e) => {
      chartMetric = Number(e.target.value);
      dailyValues(data);
      plot();
    };
    dailyValues(data);
    plot();
  }
  bindTableFilters();
}
document.querySelector(".skip-link").addEventListener("click", (event) => {
  event.preventDefault();
  $("main-content").focus();
  $("main-content").scrollIntoView();
});
window.addEventListener("hashchange", render);
reportFeedback("Loading reports…", "progress");
$("upload").disabled = $("settings").disabled = $("date").disabled = true;
let aiName = "";
let aiNotice = "";
let publicDemo = false;
async function loadProvider() {
  const config = await fetch("/api/v1/provider")
    .then((r) => r.json())
    .catch(() => ({}));
  publicDemo = config.public_demo === true;
  $("demo-note").hidden = !publicDemo;
  $("ads-open").hidden = $("upload").hidden = publicDemo;
  aiName =
    config.provider === "gemini"
      ? "Gemini"
      : config.provider === "openai"
        ? "OpenAI"
        : "";
  aiNotice =
    aiName === "Gemini"
      ? "Free-tier inputs may be used to improve Google products. Billing depends on your project."
      : "Charges may apply.";
  $("ai-chat").disabled = !aiName;
  $("ai-chat").checked = false;
  $("ai-label").textContent = aiName ? "Use " + aiName : "Local mode";
  $("ai-notice").textContent = aiName
    ? "Shares your question and prior settings. Full mode also sends unnamed metrics. " +
      aiNotice
    : "Cloud interpretation is off.";
}
document.addEventListener("DOMContentLoaded", () => {
  loadProvider()
    .then(() => Promise.all([load("campaigns"), load("terms")]))
    .then(() => {
      $("status").textContent = "";
      $("upload").disabled = $("settings").disabled = $("date").disabled = false;
      render();
    })
    .catch((e) => {
      reportFeedback(e.message + " Reload to retry.", "error");
    });
});
