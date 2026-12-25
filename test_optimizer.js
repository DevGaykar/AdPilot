const { test } = require("node:test");
const assert = require("node:assert/strict");
const {
  scenario,
  optimize,
  project,
  range,
  planCSV,
} = require("./static/optimizer.js");
const row = (cost_inr, conversions, conversion_value_inr) => ({
  campaign: '=A,"B"',
  clicks: 40,
  cost_inr,
  conversions,
  conversion_value_inr,
});
const rows = [row(100, 4, 400), row(100, 10, 100), row(100, 2, 500)];
test("objective, caps, sparse data and fixed spend", () => {
  for (const cap of [10, 25, 40]) {
    for (const goal of ["conversions", "cpa", "roas"]) {
      const plan = scenario(rows, 300, cap, goal);
      const shift = goal === "roas" ? cap : -cap;
      assert.deepEqual(optimize(plan), [100 + shift, 100 - shift, 100]);
      assert.deepEqual(optimize(plan, 0, 100), [100, 100, 100]);
    }
  }
  assert.throws(() => scenario(rows, -1, 10, "roas"));
  assert.deepEqual(optimize(scenario(rows.slice(0, 1), 47, 40, "roas")), [47]);
});
test("compare with exhaustive small integer allocations", () => {
  for (let budget = 15; budget <= 90; budget++) {
    const plan = scenario(
      [row(10, 5, 60), row(12, 6, 50), row(9, 4, 30)],
      budget,
      40,
      "conversions",
    );
    const result = optimize(plan);
    const score = project(plan, result)[0];
    const [a, b, c] = plan;
    for (let i = a.lo; i <= a.hi; i++)
      for (let j = b.lo; j <= b.hi; j++) {
        const k = budget - i - j;
        if (k >= c.lo && k <= c.hi)
          assert.ok(score + 1e-9 >= project(plan, [i, j, k])[0]);
      }
    for (let index = 0; index < 3; index++)
      for (const pin of range(plan, index)) {
        const amounts = optimize(plan, index, pin);
        assert.equal(amounts[index], pin);
        assert.equal(
          amounts.reduce((a, b) => a + b),
          budget,
        );
        amounts.forEach((x, i) =>
          assert.ok(x >= plan[i].lo && x <= plan[i].hi),
        );
      }
  }
});
test("diminishing returns, zero spend and spreadsheet-safe names", () => {
  const plan = scenario([...rows, row(0, 5, 0)], 1200, 25, "roas");
  assert.deepEqual(project(plan, [400, 400, 400, 0]), [32, 37.5, 2000 / 1200]);
  assert.ok(planCSV(plan, optimize(plan), "roas", 25).includes(`"'=A,""B"""`));
});
