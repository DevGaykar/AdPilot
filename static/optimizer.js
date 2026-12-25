// Whole INR. The baseline uses largest remainders to conserve the requested budget.
const sum = (a) => a.reduce((s, x) => s + x, 0);
function scenario(rows, budget, limit, goal) {
  const total = sum(rows.map((r) => +r.cost_inr));
  if (!total || !Number.isSafeInteger(budget) || budget < 1 || budget > 1e10)
    throw Error("Enter a whole budget between ₹1 and ₹10 billion.");
  const exact = rows.map((r) => (budget * r.cost_inr) / total);
  const base = exact.map(Math.floor);
  const order = base
    .map((_, i) => i)
    .sort((i, j) => exact[j] - base[j] - (exact[i] - base[i]));
  for (let i = 0, left = budget - sum(base); i < left; i++) base[order[i]]++;
  return rows.map((r, i) => {
    const value = Number(
      goal === "roas" ? r.conversion_value_inr : r.conversions,
    );
    const eligible =
      r.clicks >= 20 && r.conversions >= 3 && value > 0 && r.cost_inr > 0;
    const cap = eligible ? Math.floor((base[i] * limit) / 100) : 0;
    return {
      r,
      base: base[i],
      lo: base[i] - cap,
      hi: base[i] + cap,
      eligible,
      weight: cap ? (value * value) / r.cost_inr : 0,
    };
  });
}
// Maximize sum(sqrt(weight * allocation)) by equalizing marginal returns
// subject to bounds. One manual allocation can be pinned during rebalancing.
function optimize(plan, pin = -1, amount = 0) {
  const budget = sum(plan.map((p) => p.base));
  const bounds = plan.map(({ lo, hi }, i) =>
    i === pin ? { lo: amount, hi: amount } : { lo, hi },
  );
  // Buy the nth rupee when its gain clears the common threshold:
  // k * weight >= (sqrt(n) + sqrt(n - 1))² / 4. Invert for integer n.
  const at = (k) =>
    plan.map(({ weight }, i) => {
      const x = k * weight;
      const units = x < 0.25 ? 0 : Math.floor(x + 0.5 + 1 / (16 * x));
      return Math.max(bounds[i].lo, Math.min(bounds[i].hi, units));
    });
  let low = 0,
    high = Math.max(0, ...plan.map((p) => (p.weight ? p.hi / p.weight : 0)));
  for (let n = 0; n < 320; n++) {
    const mid = (low + high) / 2;
    if (mid === low || mid === high) break;
    if (sum(at(mid)) <= budget) low = mid;
    else high = mid;
  }
  const result = at(low);
  // Distribute rounding residue in order of incremental benefit.
  const gain = (i) =>
    Math.sqrt(plan[i].weight) /
    (Math.sqrt(result[i] + 1) + Math.sqrt(result[i]));
  const order = result
    .map((_, i) => i)
    .filter((i) => result[i] < bounds[i].hi)
    .sort((a, b) => gain(b) - gain(a));
  let left = budget - sum(result);
  for (const i of order) {
    if (!left) break;
    result[i]++;
    left--;
  }
  if (left) throw Error("Allocation outside feasible range.");
  return result;
}
function range(plan, i) {
  const room = sum(plan.map((p, j) => (i === j ? 0 : p.hi - p.base)));
  const p = plan[i];
  return [Math.max(p.lo, p.base - room), Math.min(p.hi, p.base + room)];
}
function project(plan, amounts) {
  const factor = (p, i) =>
    p.r.cost_inr > 0 ? Math.sqrt(amounts[i] / p.r.cost_inr) : 0;
  const conversions = sum(plan.map((p, i) => factor(p, i) * p.r.conversions));
  const revenue = sum(
    plan.map((p, i) => factor(p, i) * p.r.conversion_value_inr),
  );
  const budget = sum(amounts);
  return [
    conversions,
    conversions ? budget / conversions : null,
    revenue / budget,
  ];
}
function planCSV(plan, amounts, goal, limit) {
  const quote = (x) =>
    '"' +
    String(x)
      .replace(/^(?=\s*[=+@-]|[\t\r\n])/, "'")
      .replaceAll('"', '""') +
    '"';
  return [
    "Campaign,Goal,Cap percent,Mature spend INR,Baseline INR,Scenario INR,Change INR,Estimated conversions,Estimated ROAS,Evidence",
    ...plan.map((p, i) => {
      const [sales, , roas] = project([p], [amounts[i]]);
      return [
        quote(p.r.campaign),
        goal,
        limit,
        p.r.cost_inr,
        p.base,
        amounts[i],
        amounts[i] - p.base,
        sales.toFixed(2),
        amounts[i] ? roas.toFixed(2) : "",
        p.eligible ? "Eligible" : "Limited",
      ].join(",");
    }),
  ].join("\r\n");
}
if (typeof module !== "undefined")
  module.exports = { scenario, optimize, project, range, planCSV };
