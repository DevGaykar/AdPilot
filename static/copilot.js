// Financial answers always use the active reports and the shared optimizer.
const measures = {
  roas: ["ROAS", multiple, /roas|return on ad/],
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
    /budget|allocat|simulat|redistribut|what if|₹|current plan/.test(q) ||
    (prev?.topic === "budget" && follow_up && !named && !/compare|versus/.test(q))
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
    .filter((r) => q.includes(r.campaign.toLowerCase()))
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
  const rows = c.data.campaigns;
  const selected = names.length ? names : follow_up ? prev?.names || [] : [];
  const result = {
    topic,
    metric,
    names: [],
    items: [],
    link: "campaigns",
    source: c,
    scope: "All reported days",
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
    const flags = t.data.terms
      .filter((r) => r.action === "Review intent")
      .sort((a, b) => b.mature - a.mature);
    return {
      ...result,
      source: t,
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
      .sort((a, b) => (ascending ? 1 : -1) * (a[metric] - b[metric]))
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
      const item = selected.length
        ? targets[0]
        : targets.find((r) =>
            ["above_target", "no_conversions"].includes(r.signal),
          ) || targets[0];
      if (!item)
        return {
          ...result,
          text: "The selected campaign has no mature rows yet.",
        };
      const m = item.metrics;
      return {
        ...result,
        names: [m.campaign],
        text: `${m.campaign} · ${item.signal.replaceAll("_", " ")}. ${item.action}`,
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
    const match = q
      .replaceAll(",", "")
      .match(/-?\d+(?:\.\d+)?\s*(?:k\b|lakhs?\b)?/);
    const budget = match
      ? parseFloat(match[0]) *
        (match[0].includes("lakh") ? 100000 : match[0].includes("k") ? 1000 : 1)
      : (prev?.budget ?? Math.round(total));
    if (
      !Number.isSafeInteger(budget) ||
      budget < 1 ||
      budget > 1e10 ||
      q.includes("%")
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
      text: `${money(budget)} for ${goal === "conversions" ? goal : goal.toUpperCase()} with a ±${limit}% cap. Historical mix → optimized estimate at equal spend. Assumes diminishing returns, not guaranteed results.`,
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

{
  const chat = $("chat"),
    log = $("messages"),
    input = $("question");
  let prev = null,
    revision = 0;
  const starters = [
    "Which campaign has the highest ROAS?",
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
    input.value = "";
    $("send").disabled = false;
    log.innerHTML = `<div class="greeting">${icon("spark")}<h2>What would you like to explore?</h2><p>Compare results, find spend to review or test a new budget. Answers use reports in this tab.</p></div>`;
    prompts(starters);
  }
  function source(c) {
    return (c.demo ? "Demo" : c.file.name) + " · " + c.as_of;
  }
  document.addEventListener("reportloaded", reset);
  $("ask").onclick = () => {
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
      names = campaignNames(q, state.campaigns.data.campaigns);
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
      if ($("ai-chat").checked) {
        mode = "AI unavailable · local";
        try {
          const res = await fetch("/api/v1/copilot", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              question: raw,
              previous_topic: prev?.topic,
              previous_metric: prev?.metric,
            }),
          });
          const parsed = await res.json();
          if (parsed.status === "completed") {
            query = parsed.intent;
            mode = "AI interpreted";
          } else if (parsed.status === "missing_key")
            mode = "No API key · local";
        } catch {}
      }
      if (current !== revision) return;
      const answer = await answerQuestion(q, query, prev, names);
      if (current !== revision) return;
      prev = answer;
      reply.innerHTML = `<small>${mode} · ${escapeText(answer.scope)}</small><p>${escapeText(answer.text)}</p>
 ${answer.items.map(([k, v]) => `<div class="row"><span>${escapeText(k)}</span><b>${escapeText(v)}</b></div>`).join("")}
 <small>${escapeText(source(answer.source))}</small><button>Open ${answer.link === "budget" ? "Budget Lab" : pages[answer.link][0]} →</button>`;
      reply.querySelector("button").onclick = () => {
        if (answer.link === "budget" && !answer.live)
          state.campaigns.pendingPlan = {
            goal: answer.goal,
            budget: answer.budget,
            limit: answer.limit,
          };
        chat.close();
        if (page === answer.link) {
          if (page === "budget" && !answer.live) render();
        } else location.hash = answer.link;
      };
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
        log.scrollTop = log.scrollHeight;
        if (chat.open) input.focus();
      }
    }
  };
}
