// No saved plan or cloud calls required for dashboard exports.
$("pdf-report").disabled = !state.campaigns;
document.addEventListener("reportloaded", () => {
  $("pdf-report").disabled = !(state.campaigns && state.terms);
});
$("pdf-report").onclick = () =>
  downloadReport(currentKind(), page === "budget");
async function downloadReport(kind, budget) {
  const button = $("pdf-report");
  const c = state[kind];
  const source = c.demo ? "AdPilot demo · " + kind : c.file.name;
  button.disabled = true;
  reportFeedback("Preparing your PDF…", "progress");
  try {
    const options = { method: "POST" };
    let url = "/api/v1/reports/";
    if (budget) {
      if (!c.activePlan) throw Error("Set a valid budget before exporting.");
      const { before, after, goal, limit, rows } = c.activePlan;
      url += "budget";
      options.headers = { "Content-Type": "application/json" };
      options.body = JSON.stringify({
        before,
        after,
        goal,
        limit,
        rows,
        source,
        cutoff: c.as_of,
        lag: c.lag,
        target: c.target,
      });
    } else {
      url +=
        "performance?" +
        new URLSearchParams({
          kind,
          as_of: c.as_of,
          lag: c.lag,
          target: c.target,
        });
      options.body = new FormData();
      options.body.append("file", c.file, source);
    }
    const response = await fetch(url, options);
    if (!response.ok)
      throw Error(
        "Could not create the report. Check your report settings and retry.",
      );
    const link = document.createElement("a");
    link.href = URL.createObjectURL(await response.blob());
    link.download = `AdPilot-${budget ? "budget" : kind}-${c.as_of}.pdf`;
    link.click();
    reportFeedback("PDF download started.");
    setTimeout(() => URL.revokeObjectURL(link.href), 1500);
  } catch (e) {
    reportFeedback(e.message, "error");
  } finally {
    button.disabled = false;
  }
}
