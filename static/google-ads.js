function showAdsSource(c) {
  const panel = $("ads-source");
  const meta = c.ads;
  panel.hidden = !meta || page === "actions";
  if (panel.hidden) return;
  const same = state.campaigns.ads === state.terms.ads;
  panel.innerHTML = `<div><strong>${escapeText(meta.name)} · •••• ${escapeText(meta.last4)}</strong>
 <small>${meta.start} to ${meta.end} · ${escapeText(meta.timezone)} · INR · ${meta.campaignCount} campaign rows · ${meta.termCount} search term rows</small>
 <small>${same ? "Google may omit some queries." : "The two reports now have different sources."} Imported ${escapeText(meta.time)}.</small></div>
 <button>Import again</button>`;
  panel.querySelector("button").onclick = () => $("ads-open").click();
}

{
  const modal = document.createElement("dialog");
  modal.id = "ads";
  modal.setAttribute("aria-labelledby", "ads-title");
  modal.innerHTML = `<form id="ads-form">
 <div class="row"><h2 id="ads-title">Import from Google Ads</h2><button type="button" id="ads-close" aria-label="Close Google Ads">×</button></div>
 <p>Read-only Search reporting · INR accounts</p>
 <div id="ads-tabs"><button type="button" id="ads-live">My account</button><button type="button" id="ads-sample">Try sample data</button></div>
 <div id="ads-info" role="status"></div>
 <button id="ads-verify" type="button" hidden>Verify connection</button>
 <fieldset id="ads-dates" hidden>
 <label>Reporting period<select id="ads-period"><option value="7">Last 7 complete days</option><option value="14">Last 14 complete days</option><option value="30" selected>Last 30 complete days</option><option value="90">Last 90 complete days</option><option value="custom">Custom dates</option></select></label>
 <div class="ads-fields">
 <label>Start date<input type="date" required id="ads-start"></label>
 <label>End date<input type="date" required id="ads-end"></label>
 <label>Target CPA (₹)<input type="number" id="ads-target" required min="0.01" max="100000000" step=".01" value="300"></label>
 <label>Conversion lag (days)<input type="number" required min="0" max="365" id="ads-lag" value="7"></label>
 </div>
 <p>Replaces both reports in this tab. Saved plans stay intact. Google may omit queries. Check that conversion goals and values are comparable.</p>
 <button class="primary" id="ads-submit">Import reports</button>
 </fieldset>
 <p id="ads-error" role="alert"></p>
 </form>`;
  document.body.append(modal);
  const form = $("ads-form"),
    info = $("ads-info"),
    dates = $("ads-dates"),
    error = $("ads-error");
  let sample = false,
    today,
    busy = false;
  async function call(path, body) {
    const res = await fetch("/api/v1/google-ads/" + path, {
      method: body ? "POST" : "GET",
      cache: "no-store",
      headers: { "X-AdPilot": "dashboard", "Content-Type": "application/json" },
      body: body ? JSON.stringify(body) : undefined,
    });
    const result = await res.json();
    if (!res.ok)
      throw Error(
        typeof result.detail === "string"
          ? result.detail
          : "Check the date range and retry.",
      );
    return result;
  }
  async function run(action) {
    if (busy) return;
    busy = true;
    form.setAttribute("aria-busy", "true");
    error.textContent = "";
    for (const control of form.elements) control.disabled = true;
    try {
      await action();
    } catch (e) {
      error.textContent = e.message;
    } finally {
      busy = false;
      for (const control of form.elements) control.disabled = false;
      form.removeAttribute("aria-busy");
    }
  }
  function preset() {
    const n = $("ads-period").value;
    if (n === "custom") return;
    const ago = (d) =>
      new Date(Date.parse(today) - d * 86400000).toISOString().slice(0, 10);
    $("ads-end").value = ago(1);
    $("ads-start").value = ago(Number(n));
  }
  function ready(date) {
    today = date;
    dates.hidden = false;
    $("ads-verify").hidden = true;
    $("ads-start").max = $("ads-end").max = today;
    if ($("ads-period").value === "custom") $("ads-period").value = "30";
    preset();
    $("ads-submit").textContent = sample
      ? "Import sample reports"
      : "Import reports";
  }
  function choose(isSample) {
    sample = isSample;
    dates.hidden = true;
    $("ads-verify").hidden = true;
    $("ads-live").setAttribute("aria-pressed", String(!sample));
    $("ads-sample").setAttribute("aria-pressed", String(sample));
    error.textContent = "";
    if (sample) {
      info.innerHTML =
        "<strong>Sample shoe store</strong><p>Explore the complete import flow with synthetic Search data. No Google account or API calls required.</p>";
      ready(
        new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Kolkata" }).format(
          new Date(),
        ),
      );
      return;
    }
    run(async () => {
      info.textContent = "Checking local configuration…";
      const status = await call("status");
      if (status.missing.length) {
        info.innerHTML = `<strong>Connect your advertiser account</strong><p>Set the missing or invalid values in your local .env file. Use a Desktop OAuth client and a Google Ads developer token.</p>
 <code>${status.missing.map(escapeText).join("<br>")}</code>
 <p>Authorize in a terminal, then restart AdPilot.</p><code>uv run python connect_ads.py</code>
 <p><a href="https://github.com/DevGaykar/AdPilot#google-ads-import" target="_blank" rel="noopener noreferrer">Setup instructions ↗</a></p>`;
      } else {
        info.innerHTML =
          "<strong>Configuration found</strong><p>Verify access and account currency before importing.</p>";
        $("ads-verify").hidden = false;
      }
    });
  }
  $("ads-open").onclick = () => {
    $("ads-target").value = state.campaigns.target;
    $("ads-lag").value = state.campaigns.lag;
    modal.showModal();
    choose(!!state.campaigns.ads?.sample);
  };
  $("ads-close").onclick = () => modal.close();
  modal.oncancel = (e) => {
    if (busy) e.preventDefault();
  };
  $("ads-live").onclick = () => choose(false);
  $("ads-sample").onclick = () => choose(true);
  $("ads-period").onchange = preset;
  $("ads-start").onchange = $("ads-end").onchange = () =>
    ($("ads-period").value = "custom");
  $("ads-verify").onclick = () =>
    run(async () => {
      const account = await call("verify", {});
      info.textContent = `${account.test ? "Test account · " : ""}${account.name} · •••• ${account.last4} · INR · ${account.timezone}`;
      ready(account.today);
    });
  form.onsubmit = (e) => {
    e.preventDefault();
    const start = $("ads-start").value,
      end = $("ads-end").value;
    if (end < start || Date.parse(end) - Date.parse(start) >= 90 * 86400000) {
      error.textContent = "Choose a range of 1 to 90 days.";
      return;
    }
    run(async () => {
      const button = $("ads-submit"),
        label = button.textContent;
      button.textContent = "Importing both reports…";
      try {
        const result = await call("import", { start, end, sample });
        const ads = {
          start,
          end,
          sample,
          name: result.name,
          last4: result.last4,
          timezone: result.timezone,
          campaignCount: result.campaigns.count,
          termCount: result.terms.count,
          time: new Date().toLocaleString(),
        };
        const updates = {};
        for (const kind of ["campaigns", "terms"]) {
          const filename = `${sample ? "Sample Ads" : result.test ? "Test Ads" : "Google Ads"} ${result.last4} ${kind} ${start} to ${end}.csv`;
          const file = new File([result[kind].csv], filename, {
            type: "text/csv",
          });
          const config = {
            file,
            ads,
            as_of: result.today,
            target: $("ads-target").value,
            lag: $("ads-lag").value,
            demo: false,
          };
          const empty = !result[kind].count;
          const data = empty
            ? { terms: [], reported_inr: 0, review_inr: 0 }
            : await post(kind === "terms" ? "analyze" : "campaigns", config);
          updates[kind] = { ...config, data, empty };
        }
        Object.assign(state, updates);
        actionSource = "campaigns";
        $("ai-chat").checked = false;
        $("depth").hidden = true;
        document.dispatchEvent(new Event("reportloaded"));
        modal.close();
        if (page === "overview") render();
        else location.hash = "overview";
      } finally {
        button.textContent = label;
      }
    });
  };
}
