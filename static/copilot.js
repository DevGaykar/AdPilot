// Financial answers always use the active reports and the shared optimizer.
const measures = {
  roas: ["ROAS", multiple, /roas|return on ad|return on investment|\broi\b/],
  cpa_inr: ["CPA", money, /cpa|cost per (acquisition|conversion)/],
  cost_inr: ["Spend", money, /spen[dt]|cost/],
  conversions: ["Conversions", num, /conversion|sales|orders/],
  clicks: ["Clicks", num, /clicks\b/],
  ctr_pct: [
    "CTR",
    (x) => (x == null ? "—" : num(x) + "%"),
    /ctr|click.through/,
  ],
  conversion_value_inr: ["Revenue", money, /revenue|conversion value/],
  cpc_inr: ["CPC", money, /cpc|cost per click/],
};
function classifyQuestion(q, prev, named) {
  const follow_up =
    /^(and|what about|how about)\b|\b(it|its|they|them|that|those|their|instead|why|same)\b/.test(
      q,
    );
  const key = [
    "cpc_inr",
    "conversion_value_inr",
    "ctr_pct",
    "cpa_inr",
    "roas",
    "cost_inr",
    "conversions",
    "clicks",
  ].find((k) => measures[k][2].test(q));
  const metric = key || (follow_up && prev?.metric) || "roas";
  const cheaper = ["cpa_inr", "cpc_inr"].includes(metric);
  const ascending =
    /lowest|least|smallest|cheapest/.test(q) ||
    (!/highest|most|largest/.test(q) && cheaper !== /worst|poor/.test(q));
  let topic = "help";
  if (/yesterday|last week|today|last month|forecast next|pause my/.test(q))
    topic = "help";
  else if (/search term|queries|query|wast|negative keyword/.test(q))
    topic = "audit";
  else if (
    /budget|allocat|simulat|distribut|what if|₹|current plan/.test(q) ||
    (prev?.topic === "budget" &&
      follow_up &&
      !named &&
      !/compare|versus/.test(q))
  )
    topic = "budget";
  else if (
    /improve|recommend|action|fix|scale|optimi|cut back|should i|why|underperform/.test(
      q,
    )
  )
    topic = "recommend";
  else if (
    named ||
    /compare|versus/.test(q) ||
    (prev?.names?.length && follow_up && key)
  )
    topic = "compare";
  else if (/rank|which|top|bottom|best|worst|most|least|highest|lowest/.test(q))
    topic = "rank";
  else if (key || /overview|summar|performance|doing|report/.test(q))
    topic = "overview";
  return {
    topic,
    metric:
      topic === "budget" && !key
        ? prev?.topic === "budget"
          ? prev.metric
          : "conversions"
        : metric,
    ascending,
    follow_up,
  };
}
const campaignNames = (q, rows) =>
  rows
    .filter((r) => {
      const name = r.campaign.toLowerCase();
      if (q.includes(name)) return true;
      if (!state.campaigns.ads) return false;
      const plain = name.replace(/ \[\d+\]$/, "").trim();
      return plain && q.includes(plain) && !q.includes(plain + " [");
    })
    .sort((a, b) => b.campaign.length - a.campaign.length)
    .filter(
      (r, i, a) =>
        !a
          .slice(0, i)
          .some((other) =>
            other.campaign.toLowerCase().includes(r.campaign.toLowerCase()),
          ),
    )
    .map((r) => r.campaign);
async function answerQuestion(q, query, prev, names) {
  const c = state.campaigns,
    t = state.terms;
  const { topic, metric, ascending, follow_up } = query;
  const [label, fmt] = measures[metric];
  const rows = c.data.campaigns ?? [];
  const selected = names.length
    ? names
    : follow_up && !/which campaigns|all campaigns/.test(q)
      ? prev?.names || []
      : [];
  const result = {
    topic,
    metric,
    names: [],
    items: [],
    link: "campaigns",
    source: c,
    scope: "All reported days",
    facts: {},
    evidence: [],
  };
  const value = (r) => fmt(r[metric]);
  if (
    page === "budget" &&
    /current plan|this plan|current allocation/.test(q)
  ) {
    const active = c.activePlan;
    if (!active)
      return { ...result, text: "Set a valid budget in Budget Lab first." };
    const { before, after, goal, limit, budget, changes } = active;
    const i = goal === "roas" ? 2 : goal === "cpa" ? 1 : 0;
    const format = [num, money, multiple][i];
    const moved = sum(changes.map(([, v]) => Math.max(0, v)));
    return {
      ...result,
      topic: "budget",
      metric: ["conversions", "cpa_inr", "roas"][i],
      link: "budget",
      live: true,
      facts: { budget, limit, moved, baseline: before[i], projected: after[i] },
      scope: "Budget Lab snapshot",
      goal,
      limit,
      budget,
      text: `Your ${money(budget)} plan shifts ${money(moved)} from the historical mix. Estimated ${goal.toUpperCase()} moves from ${format(before[i])} to ${format(after[i])}. Largest changes below. Validate the assumed diminishing returns with a controlled test.`,
      items: changes
        .filter(([, v]) => v)
        .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))
        .slice(0, 5)
        .map(([name, d]) => [name, (d > 0 ? "+" : "−") + money(Math.abs(d))]),
    };
  }
  if (topic === "audit") {
    if (t.empty)
      return {
        ...result,
        source: t,
        link: "terms",
        text: "Google returned no visible search terms. Try another period before assessing search spend.",
      };
    const flags = t.data.terms
      .filter((r) => r.action === "Review intent")
      .sort((a, b) => b.mature - a.mature);
    return {
      ...result,
      source: t,
      facts: {
        review_inr: +t.data.review_inr,
        reported_inr: +t.data.reported_inr,
        flagged: flags.length,
        lag: +t.lag,
      },
      scope: "Search terms · " + t.lag + "-day lag",
      link: "terms",
      text: `${money(t.data.review_inr)} of ${money(t.data.reported_inr)} reported spend deserves review across ${flags.length} flagged terms. Check relevance and tracking before excluding queries. This is not guaranteed savings.`,
      items: flags
        .slice(0, 5)
        .map((r) => [r.search_term + " · " + r.campaign, money(r.mature)]),
    };
  }
  if (topic === "overview") {
    const totals = c.data.totals;
    return {
      ...result,
      link: "overview",
      facts: metricsOnly(totals),
      text: `Across ${rows.length} campaigns, ${money(totals.cost_inr)} generated ${num(totals.conversions)} conversions. ${label} was ${value(totals)}.`,
      items: [...new Set([metric, "roas", "cpa_inr", "clicks"])].map((k) => [
        measures[k][0],
        measures[k][1](totals[k]),
      ]),
    };
  }
  if (topic === "rank" || topic === "compare") {
    const list = rows
      .filter((r) =>
        topic === "compare" && selected.length
          ? selected.includes(r.campaign)
          : r[metric] != null,
      )
      .sort((a, b) =>
        a[metric] == null
          ? 1
          : b[metric] == null
            ? -1
            : (ascending ? 1 : -1) * (a[metric] - b[metric]),
      )
      .slice(0, 5);
    if (!list.length)
      return {
        ...result,
        text: "No campaign has a defined " + label + " for this report.",
      };
    const single = topic === "compare" && list.length === 1;
    return {
      ...result,
      names:
        topic === "rank" ? [list[0].campaign] : list.map((r) => r.campaign),
      evidence: list,
      text: single
        ? `${list[0].campaign} recorded ${value(list[0])} for ${label}.`
        : `${ascending ? "Lowest" : "Highest"} ${label} first. ${list[0].campaign} leads this list at ${value(list[0])}. Compare conversion volume before moving spend.`,
      items: single
        ? [
            ...new Set([metric, "cost_inr", "conversions", "cpa_inr", "roas"]),
          ].map((k) => [measures[k][0], measures[k][1](list[0][k])])
        : list.map((r) => [r.campaign, value(r)]),
    };
  }
  if (topic === "budget" || topic === "recommend") {
    const report = c.review || (await post("campaigns/insights", c));
    const recs = report.recommendations;
    result.scope = "Mature data · " + c.lag + "-day lag";
    result.link = "insights";
    if (!recs.length)
      return {
        ...result,
        text: "There are no mature rows yet. Check the cutoff and conversion lag.",
      };
    if (topic === "recommend") {
      const targets = selected.length
        ? recs.filter((r) => selected.includes(r.metrics.campaign))
        : recs;
      const issues = targets
        .filter((r) => ["above_target", "no_conversions"].includes(r.signal))
        .sort(
          (a, b) =>
            Number(b.metrics.cpa_inr ?? Infinity) -
              Number(a.metrics.cpa_inr ?? Infinity) ||
            b.metrics.cost_inr - a.metrics.cost_inr,
        );
      const item = issues[0] || targets[0];
      if (!item)
        return {
          ...result,
          text: "The selected campaign has no mature rows yet.",
        };
      const m = item.metrics;
      const priority = (issues.length ? issues : targets)
        .slice(0, 8)
        .map((x) => x.metrics);
      return {
        ...result,
        evidence: priority,
        facts: { target_cpa: +c.target, lag: +c.lag, flagged: issues.length },
        table: {
          headers: ["Campaign", "CPA", "ROAS"],
          rows: priority.map((r) => [
            r.campaign,
            money(r.cpa_inr),
            multiple(r.roas),
          ]),
        },
        names: [m.campaign],
        text: `${issues.length ? issues.length + " to review. Start with " : ""}${m.campaign} · ${item.signal.replaceAll("_", " ")}. ${item.action} Check margins before reducing spend on high-ROAS campaigns.`,
        items: [
          ["Mature spend", money(m.cost_inr)],
          ["Conversions", num(m.conversions)],
          ["CPA / target", money(m.cpa_inr) + " / " + money(c.target)],
        ],
      };
    }
    const data = recs.map((x) => x.metrics),
      total = sum(data.map((r) => +r.cost_inr));
    if (!total || data.length > 500)
      return {
        ...result,
        text: "Budget Lab needs positive mature spend and up to 500 campaigns.",
      };
    const clean = q.replaceAll(",", "");
    const match =
      clean
        .match(/(?:₹|inr\b|\brs\.?)\s*(-?\d+(?:\.\d+)?\s*(?:k\b|lakhs?\b)?)/)
        ?.slice(1) ||
      clean
        .replace(/\d+(?:\.\d+)?\s*%/g, "")
        .match(/-?\d+(?:\.\d+)?\s*(?:k\b|lakhs?\b)?/);
    const budget = match
      ? parseFloat(match[0]) *
        (match[0].includes("lakh") ? 100000 : match[0].includes("k") ? 1000 : 1)
      : (prev?.budget ?? Math.round(total));
    if (
      !Number.isSafeInteger(budget) ||
      budget < 1 ||
      budget > 1e10 ||
      (q.includes("%") && !match)
    )
      return {
        ...result,
        text: "Enter a whole INR budget up to ₹10 billion. Use conservative, balanced or aggressive for the limit.",
      };
    const goal = ["roas", "conversion_value_inr"].includes(metric)
      ? "roas"
      : metric === "cpa_inr"
        ? "cpa"
        : "conversions";
    const limit = /aggressive/.test(q)
      ? 40
      : /conservative/.test(q)
        ? 10
        : /balanced/.test(q)
          ? 25
          : prev?.limit || 25;
    const plan = scenario(data, budget, limit, goal),
      amounts = optimize(plan);
    const before = project(
        plan,
        plan.map((p) => p.base),
      ),
      after = project(plan, amounts);
    return {
      ...result,
      goal,
      budget,
      limit,
      link: "budget",
      facts: {
        budget,
        limit,
        lag: +c.lag,
        baseline_conversions: before[0],
        estimated_conversions: after[0],
        baseline_cpa: before[1],
        estimated_cpa: after[1],
        baseline_roas: before[2],
        estimated_roas: after[2],
      },
      evidence: plan.map((p, i) => ({
        ...p.r,
        baseline: p.base,
        proposed: amounts[i],
      })),
      table: {
        headers: ["Campaign", "Baseline", "Plan"],
        rows: plan.map((p, i) => [
          p.r.campaign,
          money(p.base),
          money(amounts[i]),
        ]),
      },
      text:
        `${money(budget)} for ${goal === "conversions" ? goal : goal.toUpperCase()} with a ±${limit}% cap. Historical mix → optimized estimate at equal spend. Assumes diminishing returns, not guaranteed results.` +
        (before[0] > 0
          ? ` Estimated conversion change: ${num((after[0] / before[0] - 1) * 100)}%.`
          : ""),
      items: ["Conversions", "CPA", "ROAS"].map((k, i) => [
        k,
        [num, money, multiple][i](before[i]) +
          " → " +
          [num, money, multiple][i](after[i]),
      ]),
    };
  }
  return {
    ...result,
    link: "overview",
    text: "I can compare campaigns, review search spend or simulate a budget for the loaded period. Try one of the questions below.",
  };
}

function metricsOnly(row) {
  return Object.fromEntries(
    [...Object.keys(measures), "baseline", "proposed"]
      .filter((k) => k in row)
      .map((k) => [k, row[k] == null ? null : Number(row[k])]),
  );
}
const toolTitles = {
  budget: "Budget simulation",
  recommend: "Review priorities",
  audit: "Search audit",
  rank: "Ranking",
  compare: "Campaign comparison",
  overview: "Overview",
  help: "Help",
};
function renderTool(answer) {
  const t = answer.table;
  const title = toolTitles[answer.topic];
  const grid = t
    ? `<div class="agent-grid" role="region" aria-label="${title} evidence" tabindex="0">
      <table aria-label="${title} evidence">
        <thead><tr>${t.headers.map((header) => `<th scope="col">${escapeText(header)}</th>`).join("")}</tr></thead>
        <tbody>${t.rows.map(([label, ...values]) => `<tr><th scope="row">${escapeText(label)}</th>
          ${values.map((value) => `<td>${escapeText(value)}</td>`).join("")}</tr>`).join("")}</tbody>
      </table>
    </div>`
    : "";
  const evidence = answer.items.length
    ? `<dl class="tool-evidence">${answer.items.map(([label, value]) => `<div><dt>${escapeText(label)}</dt><dd>${escapeText(value)}</dd></div>`).join("")}</dl>`
    : "";
  const destination = answer.link === "budget" ? "Budget Lab" : pages[answer.link][0];
  return `<section class="tool">
    <h3>${title}</h3>
    <small class="tool-source">${escapeText(answer.scope)}<br>
      ${escapeText(answer.source.demo ? "Demo data" : answer.source.file.name)} · As of ${reportDate(answer.source)}
    </small>
    <p class="tool-answer">${escapeText(answer.text)}</p>
    ${evidence}${grid}
    <button type="button">Open ${destination} →</button>
  </section>`;
}
function openTool(answer, chat) {
  if (answer.link === "budget" && !answer.live)
    state.campaigns.pendingPlan = {
      goal: answer.goal,
      budget: answer.budget,
      limit: answer.limit,
    };
  chat.close();
  if (page !== answer.link) location.hash = answer.link;
  else if (page === "budget" && !answer.live) render();
}
function displayUsage(data) {
  if (data)
    $("quota").textContent =
      data.remaining +
      " of " +
      data.limit +
      " Copilot calls left today · resets at 00:00 UTC";
}
async function agentCall(step, data) {
  try {
    const response = await fetch("/api/v1/copilot/" + step, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    const parsed = await response.json();
    displayUsage(parsed.usage);
    return parsed;
  } catch {
    return { status: "unavailable" };
  }
}
function evidenceFor(answer, ids) {
  const rows = answer.evidence
    .slice(0, 8)
    .map((r) => ({ id: ids.get(r.campaign), ...metricsOnly(r) }));
  return {
    topic: answer.topic,
    metric: answer.metric,
    facts: answer.facts,
    rows,
  };
}
function renderAdvice(data, campaigns) {
  const named = (s) =>
    escapeText(
      s.replace(
        /#(\d+)/g,
        (token, i) => campaigns[Number(i) - 1]?.campaign ?? token,
      ),
    );
  return `<section class="agent-summary">
    <h3>AI assessment</h3>
    <p>${named(data.insight)}</p>
    <dl class="advice-details">
      <div><dt>Next step</dt><dd>${named(data.next_step)}</dd></div>
      <div><dt>Watch for</dt><dd>${named(data.caution)}</dd></div>
    </dl>
  </section>`;
}

{
  let history = [];
  $("ai-chat").onchange = () => {
    $("depth").hidden = !$("ai-chat").checked;
  };
  const chat = $("chat"),
    log = $("messages"),
    input = $("question");
  let prev = null,
    revision = 0;
  const starters = [
    "Rank ROAS and suggest improvements",
    "Where am I wasting search spend?",
    "Simulate ₹50,000 for conversions",
    "What should I improve?",
  ];
  function prompts(options) {
    $("prompts").replaceChildren();
    for (const text of options) {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = text;
      b.onclick = () => {
        input.value = text;
        $("compose").requestSubmit();
      };
      $("prompts").append(b);
    }
  }
  function reset() {
    revision++;
    prev = null;
    history = [];
    input.value = "";
    $("send").disabled = false;
    log.innerHTML = `<div class="greeting"><h2>What would you like to explore?</h2><p>Compare results, find spend to review or test a new budget. Answers use reports in this tab.</p></div>`;
    prompts(starters);
  }
  function source(c) {
    return (c.demo ? "Demo" : c.file.name) + " · " + c.as_of;
  }
  document.addEventListener("reportloaded", reset);
  $("ask").onclick = () => {
    if (aiName)
      fetch("/api/v1/copilot/usage")
        .then((r) => r.json())
        .then(displayUsage)
        .catch(() => {});
    if (!log.children.length) reset();
    if (!prev && !$("send").disabled)
      prompts(
        page === "budget"
          ? ["Explain my current plan", ...starters.slice(0, 3)]
          : starters,
      );
    $("chat-source").textContent =
      "Campaigns · " +
      source(state.campaigns) +
      "\nSearch terms · " +
      source(state.terms);
    chat.showModal();
    input.focus();
  };
  $("clear-chat").onclick = () => {
    reset();
    input.focus();
  };
  $("close-chat").onclick = () => chat.close();
  $("compose").onsubmit = async (e) => {
    e.preventDefault();
    const raw = input.value.trim();
    if (!raw || $("send").disabled) return;
    const current = revision;
    const q = raw.toLowerCase(),
      names = campaignNames(q, state.campaigns.data.campaigns ?? []);
    let query = classifyQuestion(q, prev, names.length),
      mode = "Local";
    const question = document.createElement("div"),
      reply = document.createElement("article");
    question.className = "user-line";
    question.textContent = raw;
    reply.textContent = "Checking your reports…";
    log.append(question, reply);
    input.value = "";
    $("send").disabled = true;
    prompts([]);
    log.scrollTop = log.scrollHeight;
    try {
      const useAI = $("ai-chat").checked;
      const full = useAI && $("depth").value === "full";
      const payload = { question: raw, history };
      let tools = /rank.*roas.*improve/.test(q)
          ? [
              {
                topic: "rank",
                metric: "roas",
                ascending: false,
                follow_up: false,
              },
              {
                topic: "recommend",
                metric: "cpa_inr",
                ascending: false,
                follow_up: false,
              },
            ]
          : [query],
        planned = false;
      if (useAI) {
        reply.textContent = "Choosing analyses…";
        const plan = await agentCall("plan", payload);
        if (current !== revision) return;
        if (plan.status === "completed") {
          tools = plan.tools;
          planned = true;
          mode = aiName + " · tool plan";
        } else
          mode =
            ({ missing_key: "No API key", limit: "Daily limit reached" }[
              plan.status
            ] || "AI unavailable") + " · local";
      }
      const answers = [];
      for (const tool of tools) {
        reply.textContent =
          "Checking " + toolTitles[tool.topic].toLowerCase() + "…";
        const memory = { ...prev };
        if (tool.topic === "budget" && tool.follow_up) {
          const past = history.findLast((x) => x.budget);
          if (past) Object.assign(memory, past);
        }
        const answer = await answerQuestion(q, tool, memory, names);
        if (current !== revision) return;
        answers.push(answer);
      }
      let commentary = "";
      const campaigns = state.campaigns.data.campaigns ?? [];
      if (
        planned &&
        full &&
        $("ai-chat").checked &&
        $("depth").value === "full" &&
        answers.some((a) => a.evidence.length || Object.keys(a.facts).length)
      ) {
        reply.textContent = "Reviewing the calculated results…";
        const ids = new Map(campaigns.map((r, i) => [r.campaign, i + 1]));
        const data = await agentCall("answer", {
          ...payload,
          results: answers.map((a) => evidenceFor(a, ids)),
        });
        if (current !== revision) return;
        if (data.status === "completed") {
          commentary = renderAdvice(data, campaigns);
          mode = aiName + " · AI review";
        } else
          mode =
            data.status === "limit"
              ? "Daily limit reached · calculated results"
              : "AI review unavailable · calculated results";
      }
      const answer = answers.find((a) => a.budget) || answers.at(-1);
      prev = answer;
      history = [
        ...history,
        {
          topic: answer.topic,
          metric: answer.metric,
          budget: answer.budget,
          limit: answer.limit,
        },
      ].slice(-4);
      const caveat = /return on investment|\broi\b/.test(q)
        ? "<p>ROAS measures revenue per rupee of ad spend. Profit ROI needs margins and other costs, which this report lacks.</p>"
        : "";
      reply.innerHTML = `<small class="reply-mode">${mode} · ${answers.length} ${answers.length === 1 ? "analysis" : "analyses"}</small>${caveat}${commentary}${answers.map(renderTool).join("")}`;
      reply
        .querySelectorAll("button")
        .forEach((b, i) => (b.onclick = () => openTool(answers[i], chat)));
      prompts(
        answer.budget
          ? ["What about aggressive?", "And for ROAS?", starters[0]]
          : answer.names.length
            ? ["What is its CPA?", "How should I improve it?", starters[2]]
            : starters,
      );
    } catch {
      if (current === revision) {
        reply.textContent =
          "I couldn't read this report. Check the data and try again.";
        prompts(starters);
      }
    } finally {
      if (current === revision) {
        $("send").disabled = false;
        log.scrollTop +=
          question.getBoundingClientRect().top -
          log.getBoundingClientRect().top -
          12;
        if (chat.open) input.focus();
      }
    }
  };
}
