import unittest
from audit import audit, date, D

class AuditTest(unittest.TestCase):
    def run_rows(self, *changes):
        base = dict(day="2026-12-12", campaign="A", search_term="repair",
                    impressions=100, clicks=20, cost_inr="600", conversions="0")
        return list(audit([base | c for c in changes], date(2026,12,19)).values())

    def test_aggregate(self):
        self.assertEqual(self.run_rows(dict(cost_inr="300"),dict(cost_inr="300"))[0]["action"],"Review intent")

    def test_delay(self):
        self.assertEqual(self.run_rows(dict(day="2026-12-13"))[0]["mature"],0)

    def test_fractional(self):
        self.assertEqual(self.run_rows(dict(conversions="0.5"))[0]["action"],"Converted")

    def test_sparse(self):
        self.assertEqual(self.run_rows(dict(clicks=3))[0]["action"],"Collect more data")

    def test_invalid(self):
        for value in ["NaN","-1","Infinity"]:
            with self.assertRaises(ValueError):
                self.run_rows(dict(cost_inr=value))

    def test_separate(self):
        self.assertEqual(len(self.run_rows({},dict(campaign="B"))),2)
