// Saved action plans are separate from the temporary dashboard reports.
let requestedActionPlan;

async function actionCenter() {
  const host = $("review");
  const api = "/api/v1/actions";
  const el = (id) => host.querySelector("#" + id);
  const esc = escapeText;
  const labels = {
    pending: "Pending",
    approved: "Approved",
    implemented: "Implemented",
    measured: "Measured",
    rejected: "Rejected",
  };
  let plan,
    filter = "all",
    selected,
    kind = actionSource,
    busy = false;
  host.innerHTML = `
 <section class="card save-strip">
 <div><h2>Build a plan from a report</h2><p>Save a report to review suggested actions. To save a forecast and its allocation for a test, use Save experiment in <a href="#budget">Budget Lab</a>.</p></div>
 <label for="plan-source">Report to save<select id="plan-source"></select></label>
 <button class="primary" id="save-plan">Save plan</button></section>
 <p id="plan-error" role="alert"></p><p id="plan-progress" role="status"></p>
 <section id="workspace" hidden>
 <div class="row plan-head"><label for="saved-plans">Saved plans<select id="saved-plans"></select></label>
 <div class="row"><a id="plan-pdf" download>Download PDF ↓</a><a id="export-plan" download>Export approved ↓</a><button id="delete-plan">Delete plan</button></div></div>
 <p id="plan-meta"></p>
 <details id="snapshot"><summary>View saved report</summary><div class="scroll" id="snapshot-data" role="region" aria-label="Saved report data" tabindex="0"></div></details>
 <div id="plan-stats"></div>
 <div id="experiment-panel"></div>
 <div class="action-columns"><div class="card queue"><div class="row"><h2>Action queue</h2><select id="task-filter" aria-label="Filter actions"><option value="all">All statuses</option>${Object.entries(
   labels,
 )
   .map(([k, v]) => `<option value="${k}">${v}</option>`)
   .join("")}</select></div><div id="task-list"></div></div>
 <section class="card" id="task-details" aria-label="Selected action" tabindex="-1"></section></div></section>
 <section class="card" id="no-plans" hidden><h2>Start with the current report</h2><p>Save a campaign report to review CPA priorities, growth tests and spending spikes. Save a search term report to find possible negative keywords. You can revisit either plan after restarting AdPilot.</p></section>`;
  for (const [key, label] of [
    ["campaigns", "Campaigns"],
    ["terms", "Search terms"],
  ]) {
    const c = state[key];
    el("plan-source").add(
      new Option(
        label + " · " + (c.demo ? "Demo" : c.file.name) + " · " + c.as_of,
        key,
      ),
    );
  }
  el("plan-source").value = kind;
  el("plan-source").onchange = (e) => (kind = actionSource = e.target.value);
  el("snapshot").ontoggle = () => {
    if (!el("snapshot").open || el("snapshot-data").children.length) return;
    run(async () => {
      const snapshot = await request("/" + plan.id + "/snapshot");
      const rows =
        plan.kind === "campaigns" ? snapshot.campaigns : snapshot.terms;
      const fields =
        plan.kind === "campaigns"
          ? [
              ["campaign", "Campaign"],
              ["cost_inr", "Spend", money],
              ["clicks", "Clicks", num],
              ["conversions", "Conversions", num],
              ["cpa_inr", "CPA", money],
              ["roas", "ROAS", multiple],
            ]
          : [
              ["campaign", "Campaign"],
              ["search_term", "Search term"],
              ["cost", "Total spend", money],
              ["mature", "Eligible spend", money],
              ["clicks", "Eligible clicks", num],
              ["sales", "Conversions", num],
              ["action", "Action"],
            ];
      el("snapshot-data").innerHTML = rows.length
        ? `<table aria-label="Saved report"><thead><tr>${fields.map(([, label]) => `<th scope="col">${label}</th>`).join("")}</tr></thead>
          <tbody>${rows.map((row) => `<tr>${fields.map(([key, , format], index) => {
            const value = esc(format ? format(row[key]) : row[key] ?? "—");
            return index === 0 ? `<th scope="row">${value}</th>` : `<td>${value}</td>`;
          }).join("")}</tr>`).join("")}</tbody></table>`
        : "No mature results.";
    });
  };
  async function request(path = "", options) {
    const response = await fetch(api + path, options);
    const data = await response.json();
    if (!response.ok)
      throw Error(
        typeof data.detail === "string"
          ? data.detail
          : "Check your input and try again.",
      );
    return data;
  }
  async function run(fn) {
    if (busy) return;
    busy = true;
    el("plan-error").textContent = "";
    el("plan-progress").textContent = "Working…";
    host.setAttribute("aria-busy", "true");
    try {
      await fn();
    } catch (error) {
      el("plan-error").textContent = error.message;
      el("plan-error").scrollIntoView({ block: "nearest" });
    } finally {
      busy = false;
      host.removeAttribute("aria-busy");
      el("plan-progress").textContent = "";
    }
  }
  async function refresh(id) {
    const plans = await request();
    el("no-plans").hidden = !!plans.length;
    el("workspace").hidden = !plans.length;
    if (!plans.length) return;
    const list = el("saved-plans");
    list.replaceChildren();
    for (const p of plans)
      list.add(new Option(`#${p.id} · ${p.title} · ${p.cutoff}`, p.id));
    await openPlan(id || plans[0].id);
  }
  async function openPlan(id) {
    plan = await request("/" + id);
    el("snapshot").open = false;
    el("snapshot-data").replaceChildren();
    el("saved-plans").value = plan.id;
    filter = "all";
    selected = null;
    el("task-filter").value = filter;
    renderPlan();
  }
  el("saved-plans").onchange = (e) => run(() => openPlan(e.target.value));
  el("save-plan").onclick = () =>
    run(async () => {
      if (state[kind].empty)
        throw Error(
          "No visible search terms to save. Select campaigns or import another period.",
        );
      const c = state[kind],
        form = new FormData();
      form.append(
        "file",
        c.file,
        c.demo ? "Demo " + kind + ".csv" : c.file.name,
      );
      const params = new URLSearchParams({
        kind,
        as_of: c.as_of,
        lag: c.lag,
        target: c.target,
      });
      const saved = await request("?" + params, { method: "POST", body: form });
      await refresh(saved.id);
    });
  el("delete-plan").onclick = () => {
    if (
      confirm(
        "Permanently delete this saved plan, its report and all decision history?",
      )
    )
      run(async () => {
        await request("/" + plan.id, { method: "DELETE" });
        await refresh();
      });
  };
  el("task-filter").onchange = (e) => {
    filter = e.target.value;
    selected = null;
    renderPlan();
  };
  function renderExperiment(experiment, task) {
    const panel = el("experiment-panel");
    if (!experiment) {
      panel.replaceChildren();
      return;
    }
    const follow = experiment.followup;
    const observed = follow?.totals;
    const actual = new Map((follow?.campaigns ?? []).map((row) => [row.campaign, row.cost_inr]));
    const ready = ["implemented", "measured"].includes(task.status);
    const lines = [
      ["Spend", money, experiment.budget, experiment.budget, observed?.cost_inr],
      ["Conversions", num, experiment.before[0], experiment.after[0], observed?.conversions],
      ["CPA", money, experiment.before[1], experiment.after[1], observed?.cpa_inr],
      ["ROAS", multiple, experiment.before[2], experiment.after[2], observed?.roas],
    ];
    const table = (title, headers, rows) => `<div class="scroll experiment-table" role="region" aria-label="${title}" tabindex="0">
      <table aria-label="${title}"><thead><tr>${headers.map((h) => `<th scope="col">${h}</th>`).join("")}</tr></thead>
      <tbody>${rows.map(([label, ...values]) => `<tr><th scope="row">${esc(label)}</th>${values.map((v) => `<td>${v}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
    const goal = { conversions: "Maximize conversions", cpa: "Minimize CPA", roas: "Maximize ROAS" }[experiment.goal];
    panel.innerHTML = `<section class="card experiment-card" aria-labelledby="experiment-title">
      <div class="row"><h2 id="experiment-title" tabindex="-1">Forecast and follow-up</h2><span class="badge">${labels[task.status]}</span></div>
      <p>${money(experiment.budget)} · ${goal} · ±${experiment.limit}% cap</p>
      <p>Baseline data: ${experiment.baseline_start} to ${experiment.baseline_end} (${experiment.baseline_days} days).
      Both estimates use the same budget and assume diminishing returns. Observed results alone cannot establish causation.</p>
      ${table("Forecast and observed results", ["Metric", "Historical split estimate", "Scenario forecast", "Observed"],
        lines.map(([label, format, ...values]) => [label, ...values.map(format)]))}
      ${follow ? `<div class="experiment-observed">
        <h3>Follow-up report</h3><p>${esc(follow.source)} · ${follow.start} to ${follow.end} · As of ${follow.cutoff}</p>
        ${follow.note ? `<p>${esc(follow.note)}</p>` : ""}
        ${follow.warnings.length ? `<ul class="experiment-warnings">${follow.warnings.map((message) => `<li>${esc(message)}</li>`).join("")}</ul>` : ""}
        ${follow.missing.length ? `<p>Missing from follow-up: ${esc(follow.missing.join(", "))}</p>` : ""}
        ${follow.decision ? `<p><strong>Recorded decision:</strong> ${esc(follow.decision)}. ${esc(follow.decision_note)}</p>` : ""}
      </div>` : `<p>${ready ? "Upload the campaign report for your follow-up window." : "Approve the test and mark it implemented in the action queue to unlock follow-up."}</p>`}
      <details><summary>View campaign allocations</summary>
        ${table("Saved campaign allocations", ["Campaign", "Historical split", "Proposed", "Observed spend"],
          experiment.rows.map((row) => [row.campaign, money(row.baseline), money(row.proposed), money(actual.get(row.campaign))]))}
      </details>
      ${ready ? `<details ${follow ? "" : "open"}><summary>${follow ? "Replace follow-up report" : "Upload follow-up report"}</summary>
        <form id="experiment-followup" class="experiment-form">
          <p>Use the campaign CSV format. Include only dates in this window and allow ${plan.lag} days after it ends.
          ${follow ? "Replacing the report clears the current decision and keeps it in decision history." : ""}</p>
          <label>Campaign CSV<input name="file" type="file" accept=".csv" required></label>
          ${publicDemo ? '<button id="load-demo-followup" type="button">Load sample follow-up</button> <a href="/samples/followup" download>Download sample CSV</a>' : ""}
          <div class="experiment-dates">
            <label>Start date<input name="start" type="date" value="${follow?.start ?? ""}" required></label>
            <label>End date<input name="end" type="date" value="${follow?.end ?? ""}" required></label>
            <label>Data as of<input name="cutoff" type="date" value="${follow?.cutoff ?? new Date().toISOString().slice(0, 10)}" required></label>
          </div>
          <label>Notes about the test<textarea name="note" maxlength="1000">${esc(follow?.note ?? "")}</textarea></label>
          <button class="primary">Compare results</button>
        </form>
      </details>` : ""}
      ${follow ? `<form id="experiment-decision" class="experiment-form">
        <h3>Decide what to do next</h3>
        <label>Decision<select name="decision" required><option value="">Choose a decision</option>
          ${["continue", "adjust", "stop"].map((value) => `<option value="${value}" ${follow.decision === value ? "selected" : ""}>${value[0].toUpperCase() + value.slice(1)}</option>`).join("")}
        </select></label>
        <label>Reason<textarea name="note" maxlength="1000">${esc(follow.decision_note ?? "")}</textarea></label>
        <button class="primary">Record decision</button>
      </form>` : ""}
    </section>`;

    async function updateExperiment(path, options) {
      const response = await fetch(`/api/v1/experiments/${plan.id}/${path}`, options);
      const data = await response.json();
      if (!response.ok) throw Error(typeof data.detail === "string" ? data.detail : "Check the experiment fields and try again.");
      plan = await request("/" + plan.id);
      renderPlan();
      el("experiment-title").focus();
    }
    if (ready && publicDemo) el("load-demo-followup").onclick = () => run(async () => {
      const response = await fetch("/samples/followup");
      if (!response.ok) throw Error("Could not load the sample follow-up.");
      const form = el("experiment-followup");
      const transfer = new DataTransfer();
      transfer.items.add(new File([await response.blob()], "demo_experiment_followup.csv"));
      form.elements.file.files = transfer.files;
      form.elements.start.value = "2026-12-22";
      form.elements.end.value = "2027-01-04";
      form.elements.cutoff.value = "2027-01-11";
    });
    if (ready) el("experiment-followup").onsubmit = (event) => {
      event.preventDefault();
      const { file, ...fields } = Object.fromEntries(new FormData(event.currentTarget));
      const body = new FormData();
      body.append("file", file);
      body.append("details", JSON.stringify({ ...fields, version: task.version }));
      run(() => updateExperiment("followup", { method: "POST", body }));
    };
    if (follow) el("experiment-decision").onsubmit = (event) => {
      event.preventDefault();
      const fields = Object.fromEntries(new FormData(event.currentTarget));
      run(() => updateExperiment("decision", {
        method: "PATCH", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...fields, version: task.version }),
      }));
    };
  }
  function renderPlan() {
    const tasks = plan.tasks;
    const count = (status) => tasks.filter((t) => t.status === status).length;
    const approved = tasks.filter((t) =>
      ["approved", "implemented", "measured"].includes(t.status),
    );
    el("export-plan").href = api + "/" + plan.id + "/export";
    el("plan-pdf").href = "/api/v1/reports/plans/" + plan.id;
    el("export-plan").hidden = !approved.length;
    el("plan-meta").textContent =
      `${plan.kind === "terms" ? "Search terms" : "Campaigns"} · Cutoff ${plan.cutoff} · ${plan.lag}-day lag · Target CPA ${money(plan.target)} · Saved ${plan.created} UTC`;
    const health =
      plan.kind === "campaigns"
        ? [
            "Spend at or below target CPA",
            plan.health == null ? "—" : plan.health + "%",
          ]
        : ["Spend to review", money(plan.review_inr)];
    el("plan-stats").innerHTML = [
      ["Awaiting decision", count("pending")],
      ["Ready to implement", count("approved")],
      ["Results logged", count("measured")],
      health,
    ]
      .map(([k, v]) => `<div><small>${k}</small><strong>${v}</strong></div>`)
      .join("");
    renderExperiment(plan.experiment, tasks[0]);
    const shown = tasks.filter((t) => filter === "all" || t.status === filter);
    if (!shown.some((t) => t.id === selected)) selected = shown[0]?.id;
    const list = el("task-list");
    list.innerHTML =
      shown
        .map(
          (t) =>
            `<button class="task" aria-pressed="${t.id === selected}"><span class="row"><small class="priority ${t.priority}">${t.priority}</small><small>${labels[t.status]}</small></span><strong>${esc(t.term || t.campaign)}</strong><span>${esc(t.title)} · ${money(t.spend)}</span></button>`,
        )
        .join("") ||
      "<p>No actions for this filter. Check the report cutoff and lag if there is no mature data.</p>";
    const buttons = [...list.querySelectorAll("button")];
    buttons.forEach((button, index) => {
      button.onclick = () => {
        if (selected !== shown[index].id) {
          selected = shown[index].id;
          buttons.forEach((item) => item.setAttribute("aria-pressed", String(item === button)));
          details(shown[index]);
        }
        if (innerWidth <= 800) {
          el("task-details").focus({ preventScroll: true });
          el("task-details").scrollIntoView({ block: "start" });
        }
      };
    });
    details(tasks.find((t) => t.id === selected));
  }
  function details(t) {
    const pane = el("task-details");
    if (!t) {
      pane.textContent = "Select a different status or save another report.";
      return;
    }
    const facts = [[plan.experiment ? "Historical spend" : "Spend", money(t.spend)]];
    if (t.average)
      facts.push(["Prior daily average", money(t.average)], ["Day", t.day]);
    else
      facts.push(
        ["Clicks", num(t.clicks)],
        ["Conversions", num(t.conversions)],
      );
    if ("cpa" in t)
      facts.push(["CPA", money(t.cpa)], ["ROAS", multiple(t.roas)]);
    const actions = {
      pending: [
        ["approve", "Approve"],
        ["edit", "Edit plan"],
        ["reject", "Reject"],
      ],
      approved: [
        ["implement", "Mark implemented"],
        ["reopen", "Reopen"],
      ],
      rejected: [["reopen", "Reopen"]],
      implemented: plan.experiment ? [] : [["measure", "Log results"]],
      measured: plan.experiment ? [] : [["measure", "Update results"]],
    };
    const next = {
      pending: "Check the evidence, then approve, revise or reject the proposed action.",
      approved: "Make the change in your ad account when ready, then record it here.",
      rejected: "Reopen this action if you want to reconsider the decision.",
      implemented: plan.experiment
        ? "Upload a comparable campaign CSV in Forecast and follow-up."
        : "Log results for a comparable period after the change.",
      measured: plan.experiment
        ? "Review the forecast comparison, then record your decision."
        : "Review the recorded results or update them when more data is available.",
    };
    pane.innerHTML = `<div class="row"><h2>${esc(t.title)}</h2><span class="badge">${labels[t.status]}</span></div>
 <p>${esc(t.campaign)}</p>
 <dl class="evidence" aria-label="Report evidence">${facts.map(([k, v]) => `<div><dt>${k}</dt><dd><strong>${esc(v)}</strong></dd></div>`).join("")}</dl>
 ${t.term ? `<p>Candidate exact-match negative · <b>[${esc(t.term)}]</b></p>` : ""}
 <h3>Implementation plan</h3><p class="instructions">${esc(t.instruction)}</p><p class="action-risk"><strong>What to watch</strong> ${esc(t.risk)}</p>
 ${t.advice ? `<div class="agent-summary"><b>${esc(t.advice.provider)} review</b><p>${esc(t.advice.rationale)}</p><p><b>Test</b> · ${esc(t.advice.experiment)}</p><p><b>Stop if</b> · ${esc(t.advice.stop_condition)}</p></div>` : ""}
 ${t.status === "pending" && aiName ? `<div class="ai-action"><button id="action-ai">${icon("spark")} ${t.advice ? "Refresh" : "Get"} AI review</button><p>1 Copilot call · Sends unnamed metrics to ${aiName}. ${aiNotice}</p></div>` : ""}
 ${t.outcome ? outcome(t) : ""}
 <div class="decision-next"><h3>Next step</h3><p>${next[t.status]}</p>
 <div class="row decisions">${actions[t.status].map(([event, label], i) => `<button data-event="${event}" class="${i ? "" : "primary"}">${label}</button>`).join("")}
 ${t.status === "pending" && t.advice ? '<button id="draft-test">Use AI draft</button>' : ""}</div>
 <div id="decision-editor"></div></div>
 <details class="decision-history" open><summary>Decision history</summary>
 ${t.history.map((h) => `<div class="event"><small>${h.created} UTC · ${esc(h.event)}</small><p>${esc(h.note)}</p></div>`).join("")}</details>`;
    pane
      .querySelectorAll("[data-event]")
      .forEach(
        (b) => (b.onclick = () => editor(t, b.dataset.event, b.textContent)),
      );
    if (el("action-ai"))
      el("action-ai").onclick = () => change(t, { event: "review" });
    if (el("draft-test"))
      el("draft-test").onclick = () => {
        editor(t, "edit", "Review AI draft");
        el("decision").elements.note.value = (
          t.advice.experiment +
          "\nStop condition: " +
          t.advice.stop_condition
        ).slice(0, 1000);
      };
  }
  function outcome(t) {
    const o = t.outcome,
      cpa = +o.conversions ? o.spend / o.conversions : null;
    const change =
      +t.cpa && cpa !== null
        ? " · " + num(100 * (cpa / t.cpa - 1)) + "% vs baseline CPA"
        : "";
    return `<div class="agent-summary"><b>Reported through ${esc(o.through)}</b><p>${money(o.spend)} spent · ${num(o.conversions)} conversions · CPA ${money(cpa)}${change}</p><p>Manual observation. Other factors may have affected performance.</p></div>`;
  }
  function editor(t, event, label) {
    const edit = event === "edit",
      measure = event === "measure";
    el("decision-editor").innerHTML = `<form id="decision"><h3>${label}</h3>
 ${event === "approve" ? "<p>Record approval in this plan. Any account changes are done separately.</p>" : ""}
 ${event === "implement" ? "<p>Confirm you made this change outside AdPilot.</p>" : ""}
 ${measure ? `<p>Enter a comparable follow-up period ending after ${plan.cutoff}.</p><label>Through<input type="date" name="through" required></label><label>Spend (₹)<input type="number" step=".01" min="0" name="spend" required></label><label>Conversions<input type="number" step=".0001" min="0" name="conversions" required></label>` : ""}
 <label>${edit ? "Revised instructions" : "Note (optional)"}<textarea name="note" maxlength="1000" ${edit ? "required" : ""}></textarea></label>
 <div class="row"><button type="button" id="cancel-action">Cancel</button><button class="primary">Confirm</button></div></form>`;
    const form = el("decision");
    if (edit) form.elements.note.value = t.instruction;
    const trigger = document.activeElement;
    el("cancel-action").onclick = () => {
      el("decision-editor").replaceChildren();
      if (trigger instanceof HTMLElement) trigger.focus();
    };
    form.onsubmit = (e) => {
      e.preventDefault();
      change(t, { event, ...Object.fromEntries(new FormData(form)) });
    };
    form.querySelector("input,textarea").focus();
  }
  function change(t, values) {
    run(async () => {
      await request("/tasks/" + t.id, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...values, version: t.version }),
      });
      plan = await request("/" + plan.id);
      renderPlan();
    });
  }
  const requested = requestedActionPlan;
  requestedActionPlan = undefined;
  await run(() => refresh(requested));
}
