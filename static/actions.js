// Saved action plans are separate from the temporary dashboard reports.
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
 <div><h2>Build a plan</h2><p>Save metrics, campaign names and any search terms in local SQLite. The original file stays in this tab.</p></div>
 <select id="plan-source" aria-label="Report to save"></select>
 <button class="primary" id="save-plan">Save plan</button></section>
 <p id="plan-error" role="alert"></p><p id="plan-progress" role="status"></p>
 <section id="workspace" hidden>
 <div class="row plan-head"><select id="saved-plans" aria-label="Saved plans"></select>
 <div class="row"><a id="plan-pdf" download>Download PDF ↓</a><a id="export-plan" download>Export approved ↓</a><button id="delete-plan">Delete plan</button></div></div>
 <p id="plan-meta"></p>
 <details id="snapshot"><summary>View saved report</summary><div class="scroll" id="snapshot-data"></div></details>
 <div id="plan-stats"></div>
 <div class="action-columns"><div class="card queue"><div class="row"><h2>Action queue</h2><select id="task-filter" aria-label="Filter actions"><option value="all">All statuses</option>${Object.entries(
   labels,
 )
   .map(([k, v]) => `<option value="${k}">${v}</option>`)
   .join("")}</select></div><div id="task-list"></div></div>
 <section class="card" id="task-details"></section></div></section>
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
          ? ["campaign", "cost_inr", "clicks", "conversions", "cpa_inr", "roas"]
          : [
              "campaign",
              "search_term",
              "cost",
              "mature",
              "clicks",
              "sales",
              "action",
            ];
      el("snapshot-data").innerHTML = rows.length
        ? `<table><thead><tr>${fields.map((k) => "<th>" + k.replaceAll("_", " ") + "</th>").join("")}</tr></thead><tbody>${rows.map((row) => "<tr>" + fields.map((k) => "<td>" + esc(row[k] ?? "—") + "</td>").join("") + "</tr>").join("")}</tbody></table>`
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
    list.querySelectorAll("button").forEach(
      (btn, i) =>
        (btn.onclick = () => {
          selected = shown[i].id;
          renderPlan();
          if (innerWidth < 800)
            el("task-details").scrollIntoView({ block: "start" });
        }),
    );
    details(tasks.find((t) => t.id === selected));
  }
  function details(t) {
    const pane = el("task-details");
    if (!t) {
      pane.textContent = "Select a different status or save another report.";
      return;
    }
    const facts = [["Spend", money(t.spend)]];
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
      implemented: [["measure", "Log results"]],
      measured: [["measure", "Update results"]],
    };
    pane.innerHTML = `<div class="row"><h2>${esc(t.title)}</h2><span class="badge">${labels[t.status]}</span></div>
 <p>${esc(t.campaign)}</p>
 <div class="evidence">${facts.map(([k, v]) => `<div><small>${k}</small><strong>${esc(v)}</strong></div>`).join("")}</div>
 ${t.term ? `<p>Candidate exact-match negative · <b>[${esc(t.term)}]</b></p>` : ""}
 <h3>Implementation plan</h3><p class="instructions">${esc(t.instruction)}</p><p>${esc(t.risk)}</p>
 ${t.advice ? `<div class="agent-summary"><b>${esc(t.advice.provider)} review</b><p>${esc(t.advice.rationale)}</p><p><b>Test</b> · ${esc(t.advice.experiment)}</p><p><b>Stop if</b> · ${esc(t.advice.stop_condition)}</p></div>` : ""}
 ${t.status === "pending" && aiName ? `<div class="ai-action"><button id="action-ai">${icon("spark")} ${t.advice ? "Refresh" : "Get"} AI review</button><p>1 Copilot call · Sends unnamed metrics to ${aiName}. ${aiNotice}</p></div>` : ""}
 ${t.outcome ? outcome(t) : ""}
 <div class="row decisions">${actions[t.status].map(([event, label], i) => `<button data-event="${event}" class="${i ? "" : "primary"}">${label}</button>`).join("")}
 ${t.status === "pending" && t.advice ? '<button id="draft-test">Use AI draft</button>' : ""}</div>
 <div id="decision-editor"></div>
 <h3>Decision history</h3>
 ${t.history.map((h) => `<div class="event"><small>${h.created} UTC · ${esc(h.event)}</small><p>${esc(h.note)}</p></div>`).join("")}`;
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
 ${event === "implement" ? "<p>Confirm you made this change outside AdPilot.</p>" : ""}
 ${measure ? `<p>Enter a comparable follow-up period ending after ${plan.cutoff}.</p><label>Through<input type="date" name="through" required></label><label>Spend (₹)<input type="number" step=".01" min="0" name="spend" required></label><label>Conversions<input type="number" step=".0001" min="0" name="conversions" required></label>` : ""}
 <label>${edit ? "Revised instructions" : "Note (optional)"}<textarea name="note" maxlength="1000" ${edit ? "required" : ""}></textarea></label>
 <div class="row"><button type="button" id="cancel-action">Cancel</button><button class="primary">Confirm</button></div></form>`;
    const form = el("decision");
    if (edit) form.elements.note.value = t.instruction;
    el("cancel-action").onclick = () => el("decision-editor").replaceChildren();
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
  await run(() => refresh());
}
