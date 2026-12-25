async function simulator(c) {
  delete c.activePlan;
  const host = $("review");
  host.textContent = "Checking mature spend…";
  try {
    const report = c.review || (await post("campaigns/insights", c));
    if (!host.isConnected) return;
    const rows = report.recommendations.map((item) => item.metrics);
    const total = sum(rows.map((r) => +r.cost_inr));
    if (!total || rows.length > 500) {
      host.textContent =
        rows.length > 500
          ? "Use a smaller report with up to 500 mature campaigns."
          : "No mature spend. Check your cutoff and conversion lag in settings.";
      return;
    }
    host.innerHTML = `<section class="card controls">
 <label>Period budget (₹)<input id="budget" type="number" min="1" max="10000000000" step="1" required></label>
 <label>Objective<select id="goal"><option value="conversions">Maximize conversions</option><option value="cpa">Minimize CPA</option><option value="roas">Maximize ROAS</option></select></label>
 <label>Change limit<select id="risk"><option value="10">Conservative · ±10%</option><option value="25" selected>Balanced · ±25%</option><option value="40">Aggressive · ±40%</option></select></label>
 <button id="opt" class="primary">${icon("spark")} Optimize</button></section>
 <p id="invalid" role="alert"></p>
 <div id="scenario">
 <div class="outcomes" id="outcomes" aria-live="polite"></div>
 <section class="card"><div class="row"><h2>Campaign allocation</h2><button id="download">Export CSV ↓</button></div>
 <p>Drag one slider to hold its value and rebalance all others. Optimize clears your adjustment.</p>
 <div class="row key"><div><span></span>Baseline <span></span>Scenario</div><b id="allocated"></b></div>
 <div id="allocation"></div></section>
 <section class="card advice"><div class="row"><h2>Plan review</h2><button id="explain">${icon("spark")} Explain with AI</button></div>
 <p id="summary"></p><p id="explanation" role="status"></p>
 <p>${aiName ? "Optional review sends unnamed metrics and budgets for up to five changes to " + aiName + ". " + aiNotice : "Local mode. Cloud review is off."}</p></section></div>
 <details class="card" open><summary>How estimates work</summary>
 <p>Based on ${money(total)} of mature spend across ${rows.length} campaigns, excluding the latest ${c.lag} days. Baseline divides your budget by historical spend share for a comparable period. Campaigns without mature rows are omitted.</p>
 <p>Estimated conversions and revenue equal historical outcomes × √(planned spend / historical spend). Zero spend contributes zero. This illustrative curve assumes diminishing returns. Large changes are especially uncertain. These estimates are not guarantees.</p>
 <p>Limits apply to the scaled baseline. Fewer than 20 clicks, fewer than 3 conversions or missing positive spend or goal value locks that share. At fixed spend, minimizing CPA and maximizing conversions give the same plan.</p></details>`;
    $("budget").value = Math.max(1, Math.round(total));
    if (c.pendingPlan) {
      $("budget").value = c.pendingPlan.budget;
      $("goal").value = c.pendingPlan.goal;
      $("risk").value = c.pendingPlan.limit;
      delete c.pendingPlan;
    }
    let plan,
      amounts,
      goal,
      limit,
      revision = 0;
    function build() {
      delete c.activePlan;
      revision++;
      const budget = $("budget").valueAsNumber;
      const valid = $("budget").checkValidity();
      $("invalid").textContent = valid
        ? ""
        : "Enter a whole budget between ₹1 and ₹10 billion.";
      $("scenario").hidden = !valid;
      if (!valid) return;
      goal = $("goal").value;
      limit = +$("risk").value;
      plan = scenario(rows, budget, limit, goal);
      amounts = optimize(plan);
      $("allocation").innerHTML = plan
        .map((p, i) => {
          const [min, max] = range(plan, i);
          return `<div class="allocation"><div><strong>#${i + 1} ${escapeText(p.r.campaign)}</strong>
 <p>${p.eligible ? (min === max ? "Fixed share" : p.r.conversions >= 20 ? "20+ conversions" : "Limited sample") : "Insufficient data · fixed"} · ${goal === "roas" ? multiple(p.r.roas) + " ROAS" : money(p.r.cpa_inr) + " CPA"}</p></div>
 <div class="tracks"><div></div><div></div></div>
 <div class="amount"></div>
 <input type="range" aria-label="Budget for ${escapeText(p.r.campaign).replaceAll('"', "&quot;")}" min="${min}" max="${max}" ${min === max ? "disabled" : ""}></div>`;
        })
        .join("");
      document.querySelectorAll(".allocation input").forEach(
        (input, i) =>
          (input.oninput = () => {
            amounts = optimize(plan, i, +input.value);
            draw();
          }),
      );
      draw();
    }
    function draw() {
      revision++;
      const before = project(
          plan,
          plan.map((p) => p.base),
        ),
        after = project(plan, amounts);
      c.activePlan = {
        rows: plan.map((p, i) => ({
          campaign: p.r.campaign,
          baseline: p.base,
          proposed: amounts[i],
        })),
        before,
        after,
        goal,
        limit,
        budget: sum(amounts),
        changes: plan.map((p, i) => [p.r.campaign, amounts[i] - p.base]),
      };
      const formats = [num, money, multiple];
      $("outcomes").innerHTML = ["Conversions", "CPA", "ROAS"]
        .map((label, i) => {
          const diff = before[i] ? 100 * (after[i] / before[i] - 1) : 0;
          const good = i === 1 ? diff < 0 : diff > 0;
          return `<div><div class="row">Estimated ${label}<span class="${Math.abs(diff) < 0.005 ? "" : good ? "gain" : "loss"}">${diff >= 0.005 ? "+" : ""}${num(diff)}%</span></div>
 <strong>${formats[i](after[i])}</strong><small>Baseline ${formats[i](before[i])}</small></div>`;
        })
        .join("");
      const largest = Math.max(...plan.map((p) => p.hi));
      $("allocated").textContent = money(sum(amounts)) + " allocated";
      document.querySelectorAll(".allocation").forEach((el, i) => {
        const p = plan[i],
          diff = amounts[i] - p.base;
        el.querySelector("input").value = amounts[i];
        el.querySelector(".amount").innerHTML =
          `<small>${money(p.base)} → </small><b>${money(amounts[i])}</b><p>${diff > 0 ? "+" : ""}${money(diff)}</p>`;
        el.querySelectorAll(".tracks div").forEach(
          (bar, j) =>
            (bar.style.width =
              ((j ? amounts[i] : p.base) * 100) / largest + "%"),
        );
      });
      const moved = sum(plan.map((p, i) => Math.max(0, amounts[i] - p.base)));
      $("summary").textContent = moved
        ? `${money(moved)} shifts between campaigns. Test the changes on a small audience and compare mature ${goal.toUpperCase()} against a control before scaling.`
        : "No shift from baseline. Check campaign eligibility and change limits.";
      $("explain").disabled = !moved;
      $("explanation").textContent = "";
    }
    $("budget").oninput =
      $("goal").onchange =
      $("risk").onchange =
      $("opt").onclick =
        build;
    $("download").onclick = () => {
      const link = document.createElement("a");
      link.href = URL.createObjectURL(
        new Blob(["\ufeff" + planCSV(plan, amounts, goal, limit)], {
          type: "text/csv;charset=utf-8",
        }),
      );
      link.download = "adpilot-" + goal + ".csv";
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    };
    $("explain").hidden = !aiName;
    $("explain").onclick = async () => {
      const version = revision,
        box = $("explanation"),
        btn = $("explain");
      btn.disabled = true;
      box.textContent = "Reviewing this plan…";
      const changes = plan
        .map(({ r, base }, i) => ({
          index: i + 1,
          baseline: base,
          proposed: amounts[i],
          spend: +r.cost_inr,
          revenue: +r.conversion_value_inr,
          conversions: +r.conversions,
        }))
        .filter((x) => x.baseline !== x.proposed)
        .sort(
          (a, b) =>
            Math.abs(b.proposed - b.baseline) -
            Math.abs(a.proposed - a.baseline),
        )
        .slice(0, 5);
      try {
        const response = await fetch("/api/v1/campaigns/budget-review", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ goal, cap_percent: limit, changes }),
        });
        const data = await response.json();
        if (version !== revision) return;
        box.textContent = data.review
          ? Object.values(data.review)
              .join(" ")
              .replace(
                /#(\d+)/g,
                (token, i) => plan[Number(i) - 1]?.r.campaign ?? token,
              )
          : data.status === "missing_key"
            ? aiName + " key missing. Your local simulation is ready."
            : "AI unavailable. Your local simulation is ready.";
      } catch {
        if (version === revision)
          box.textContent = "AI unavailable. Retry later.";
      } finally {
        if (version === revision) btn.disabled = false;
      }
    };
    build();
  } catch (e) {
    host.textContent = e.message;
  }
}
