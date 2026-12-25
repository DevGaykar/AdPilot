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
const colors = [
  "#079970",
  "#5873dd",
  "#ec9b39",
  "#9966d9",
  "#45afc4",
  "#889994",
];
const num = (n) =>
  n == null
    ? "—"
    : Number(n).toLocaleString("en-IN", { maximumFractionDigits: 2 });
const money = (n) => (n == null ? "—" : "₹" + num(n));
const multiple = (n) => (n == null ? "—" : Number(n).toFixed(2) + "×");
const metrics = [
  ["cost_inr", "Total spend", money, "money"],
  ["clicks", "Clicks", num, "click"],
  ["conversions", "Conversions", num, "goal"],
  ["roas", "ROAS", multiple, "trend"],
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
const dialog = document.querySelector("dialog");
let page,
  chartMetric = 0,
  state = {},
  uploading = false;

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
    if (kind === "terms") {
      const res = await fetch("/samples/terms");
      if (!res.ok) throw Error("Could not load search demo.");
      file = new File([await res.blob()], "demo.csv");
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
  $("picker").hidden = !upload;
  $("file").required = upload;
  $("file").value = "";
  $("error").textContent = "";
  fields();
  dialog.showModal();
}
$("kind").onchange = fields;
$("upload").onclick = () => openForm(true);
$("settings").onclick = $("date").onclick = () => openForm(false);
$("close").onclick = () => dialog.close();
async function apply(reset) {
  const kind = $("kind").value;
  const old = state[kind];
  const file = uploading ? $("file").files[0] : old.file;
  $("submit").disabled = $("reset").disabled = true;
  try {
    if (!reset && file.size > 2000000) throw Error("CSV exceeds 2 MB.");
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
    if (!reset && uploading && $("auto-pdf").checked)
      downloadReport(kind, false);
    if (page === "actions") actionSource = kind;
    if (kind !== currentKind())
      location.hash = kind === "terms" ? "terms" : "overview";
    else render();
  } catch (e) {
    $("error").textContent = e.message;
  } finally {
    $("submit").disabled = $("reset").disabled = false;
  }
}
$("form").onsubmit = (e) => {
  e.preventDefault();
  apply(false);
};
$("reset").onclick = () => apply(true);

function curve(points) {
  return points
    .map(([x, y], i) => {
      if (!i) return "M" + x + " " + y;
      const [px, py] = points[i - 1],
        mid = (px + x) / 2;
      return `C${mid} ${py} ${mid} ${y} ${x} ${y}`;
    })
    .join(" ");
}
function area(points, color, id, bottom) {
  const line = curve(points);
  return `<defs><linearGradient id="g${id}" x2="0" y2="1"><stop stop-color="${color}" stop-opacity=".22"/><stop offset="1" stop-color="${color}" stop-opacity=".01"/></linearGradient></defs>
 <path fill="url(#g${id})" d="${line} L${points.at(-1)[0]} ${bottom} L${points[0][0]} ${bottom}Z"/>
 <path fill="none" stroke="${color}" stroke-width="${id === "chart" ? 3 : 2}" d="${line}"/> `;
}
function cards(data) {
  return (
    '<div class="cards">' +
    metrics
      .map(([key, label, fmt, symbol], i) => {
        const values = data.daily.map((d) => Number(d[key]));
        const min = Math.min(...values),
          range = Math.max(...values) - min;
        const points = values.map((v, j) => [
          (j * 100) / (values.length - 1 || 1),
          38 - (34 * (v - min)) / (range || 1),
        ]);
        return `<div class="card kpi"><div class="legend"><span class="icon" style="color:${colors[i]}">${icon(symbol)}</span>${label}</div>
   <div class="value ${fmt(data.totals[key]).length > 7 ? "long" : ""}">${fmt(data.totals[key])}</div>
   ${range && points.length < 400 && !data.daily.some((d) => d[key] == null) ? `<svg class="mini" viewBox="0 0 100 44" aria-hidden="true">${area(points, colors[i], i, 44)}</svg>` : ""}</div>`;
      })
      .join("") +
    "</div>"
  );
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
  let sum = 0;
  const stops = list.map((c, i) => {
    const start = sum;
    sum += (100 * c.cost_inr) / data.totals.cost_inr;
    return colors[i] + " " + start + "% " + sum + "%";
  });
  return `<div class="charts"><section class="card"><div class="row"><h2>Performance trend</h2>
 <select aria-label="Trend metric" id="metric">${metrics.map((m, i) => `<option value="${i}" ${i === chartMetric ? "selected" : ""}>${m[1]}</option>`).join("")}</select></div>
 <div class="plot"><svg id="graph" role="img"></svg><span id="tip" hidden></span></div></section>
 <section class="card"><h2>Spend by campaign</h2>
 <div class="ring" style="background:${sum ? "conic-gradient(" + stops + ")" : "#eef1f0"}"><div><strong>${data.campaigns.length}</strong>Campaigns</div></div>
 <div class="breakdown">${list.map((c, i) => `<div class="legend">${dot(i)}${escapeText(c.campaign)}<b>${sum ? Math.round((c.cost_inr * 100) / data.totals.cost_inr) + "%" : "—"}</b></div>`).join("")}</div></section></div>`;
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
    html += `<path stroke="#e2ebe7" stroke-dasharray="4 4" d="M${left} ${y}H${w}"/><text x="${left - 10}" y="${y + 4}" text-anchor="end">${key === "cost_inr" ? "₹" : ""}${short.format((max * i) / 4)}${key === "roas" ? "×" : ""}</text>`;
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
          : area(segment, colors[chartMetric], "chart", h);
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
function table(title, controls, headers, rows) {
  return `<section class="card table"><div class="row"><h2>${title}</h2>${controls}</div>
 <div class="scroll"><table><thead><tr>${headers.map((h) => "<th>" + h + "</th>").join("")}</tr></thead>
 <tbody>${rows.map((r) => "<tr>" + r.map((c) => "<td>" + c + "</td>").join("") + "</tr>").join("")}</tbody></table></div></section>`;
}
function campaigns(data, overview) {
  return table(
    "Campaign performance",
    overview
      ? '<a href="#campaigns">View all →</a>'
      : '<input type="search" id="filter" placeholder="Find a campaign" aria-label="Find a campaign">',
    ["Campaign", "Spend", "Clicks", "CTR", "Conversions", "CPA", "ROAS"],
    data.campaigns
      .slice(0, overview ? 4 : undefined)
      .map((c, i) => [
        `<div class="legend">${dot(i)}${escapeText(c.campaign)}</div>`,
        money(c.cost_inr),
        num(c.clicks),
        c.ctr_pct == null ? "—" : num(c.ctr_pct) + "%",
        num(c.conversions),
        money(c.cpa_inr),
        multiple(c.roas),
      ]),
  );
}

function terms(data) {
  return table(
    "Spend to review · " + money(data.review_inr),
    '<input id="filter" type="search" placeholder="Find a search term" aria-label="Find a search term">',
    [
      "Search term",
      "Campaign",
      "Spend",
      "Eligible spend",
      "Eligible clicks",
      "Conversions",
      "Action",
    ],
    data.terms.map((t) => [
      escapeText(t.search_term),
      escapeText(t.campaign),
      money(t.cost),
      money(t.mature),
      num(t.clicks),
      num(t.sales),
      `<span class="badge ${t.action === "Review intent" ? "warn" : ""}">${escapeText(t.action)}</span>`,
    ]),
  );
}
async function insights(c, ai = false) {
  const host = $("review");
  host.textContent = "Preparing recommendations…";
  try {
    const result =
      ai || !c.review ? await post("campaigns/insights", c, ai) : c.review;
    c.review = result;
    const messages = {
      disabled: "Local recommendations",
      missing_key: aiName + " key missing. Showing local recommendations.",
      unavailable: "AI unavailable. Showing local recommendations.",
      completed: "AI review complete",
      awaiting_mature_data: "No mature rows. Check your report cutoff and lag.",
      no_candidates: "No campaigns flagged for AI review.",
    };
    host.innerHTML = `<div class="card"><div class="row"><h3>${messages[result.ai_status]}</h3>
   <button class="primary" id="generate">${icon("spark")} Generate AI insights</button></div>
   <p>${aiName ? "Generation sends unnamed metrics for up to five flagged campaigns to " + aiName + ". " + aiNotice : "Local mode. Cloud generation is off."} Review suggestions before acting.</p></div><br>
   <div class="reviews">${result.recommendations
     .map(
       ({ metrics: m, signal, action, ai }) => `
   <section class="card"><div class="row"><h3>${escapeText(m.campaign)}</h3><span class="badge ${["no_conversions", "above_target"].includes(signal) ? "warn" : ""}">${signal.replaceAll("_", " ")}</span></div>
   <p>${money(m.cost_inr)} spent · ${num(m.conversions)} conversions · CPA ${money(m.cpa_inr)}</p>
   <p>${escapeText(action)}</p>${
     ai
       ? Object.entries(ai)
           .map(
             ([k, v]) =>
               "<p><b>AI " +
               escapeText(k.replaceAll("_", " ")) +
               "</b> · " +
               escapeText(v) +
               "</p>",
           )
           .join("")
       : ""
   }</section>`,
     )
     .join("")}</div>`;
    host.querySelector("button").hidden = !aiName;
    host.querySelector("button").onclick = () => insights(c, true);
  } catch (e) {
    host.textContent = e.message;
  }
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
    .forEach((a) => a.classList.toggle("active", a.hash === "#" + page));
  document.querySelector("h1").textContent = pages[page][0];
  $("subtitle").textContent =
    pages[page][1] +
    (["terms", "insights"].includes(page)
      ? ` Target ${money(c.target)} · ${c.lag}-day lag.`
      : "");
  $("source").textContent = c.demo
    ? "Demo data"
    : c.ads
      ? c.ads.sample
        ? "Sample Ads"
        : "Google Ads"
      : c.file.name;
  $("date").innerHTML =
    icon("calendar") +
    "As of " +
    new Date(c.as_of).toLocaleDateString("en-GB", { timeZone: "UTC" });
  const data = c.data;
  $("content").innerHTML =
    page === "overview"
      ? cards(data) + charts(data) + campaigns(data, true)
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
      plot();
    };
    plot();
  }
  if ($("filter")) {
    const empty = document.createElement("p");
    empty.textContent = "No matches found.";
    empty.hidden = true;
    $("content").append(empty);
    $("filter").oninput = (e) => {
      let count = 0;
      document.querySelectorAll("tbody tr").forEach((row) => {
        row.hidden = !row.cells[0].textContent
          .toLowerCase()
          .includes(e.target.value.toLowerCase().trim());
        if (!row.hidden) count++;
      });
      empty.hidden = count > 0;
    };
  }
}
window.addEventListener("hashchange", render);
$("status").textContent = "Loading reports…";
$("upload").disabled = $("settings").disabled = $("date").disabled = true;
let aiName = "";
let aiNotice = "";
async function loadProvider() {
  const config = await fetch("/api/v1/provider")
    .then((r) => r.json())
    .catch(() => ({}));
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
Promise.all([load("campaigns"), load("terms"), loadProvider()])
  .then(() => {
    $("status").textContent = "";
    $("upload").disabled = $("settings").disabled = $("date").disabled = false;
    render();
  })
  .catch((e) => {
    $("status").textContent = e.message + " Reload to retry.";
  });
