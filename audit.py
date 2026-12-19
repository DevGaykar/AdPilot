"""AdPilot Search audit. All money in INR."""
import argparse
import csv
from datetime import date
from decimal import Decimal as D
from pathlib import Path


def audit(rows, as_of, target=D(300), lag=7):
    if not target.is_finite() or target <= 0 or lag < 0:
        raise ValueError("Use positive target CPA and nonnegative lag")
    groups = {}
    for line, row in enumerate(rows, 2):
        try:
            age = (as_of - date.fromisoformat(row["day"])).days
            key = (row["campaign"].strip(), row["search_term"].strip().casefold())
            impressions, clicks = int(row["impressions"]), int(row["clicks"])
            cost, sales = D(row["cost_inr"]), D(row["conversions"])
            if (not all(key) or age < 0 or not 0 <= clicks <= impressions
                    or not all(x.is_finite() and x >= 0 for x in (cost, sales))):
                raise ValueError
        except (ArithmeticError, AttributeError, TypeError, ValueError, KeyError) as exc:
            raise ValueError(f"Invalid input on row {line}") from exc
        g = groups.setdefault(key, dict(cost=D(0), mature=D(0), clicks=0, sales=D(0)))
        g["cost"] += cost
        g["sales"] += sales
        if age >= lag:
            g["mature"] += cost
            g["clicks"] += clicks
    if not groups:
        raise ValueError("No search terms")
    for g in groups.values():
        if g["sales"]:
            g["action"] = "Converted"
        elif g["mature"] >= 2 * target and g["clicks"] >= 20:
            g["action"] = "Review intent"
        elif g["cost"] > g["mature"]:
            g["action"] = "Wait for conversions"
        else:
            g["action"] = "Collect more data"
    return groups


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("file", nargs="?", default=Path(__file__).with_name("demo.csv"))
    p.add_argument("--as-of", type=date.fromisoformat, default=date(2026, 12, 19))
    p.add_argument("--target", type=D, default=D(300))
    p.add_argument("--lag", type=int, default=7)
    args = p.parse_args()
    with open(args.file, encoding="utf-8-sig", newline="") as f:
        data = audit(csv.DictReader(f), args.as_of, args.target, args.lag)
    review = sum(g["mature"] for g in data.values() if g["action"] == "Review intent")
    print("Reported spend INR", sum(g["cost"] for g in data.values()))
    print("Spend to review INR", review, "(not guaranteed savings)")
    for (campaign, term), g in sorted(data.items(), key=lambda item: -item[1]["mature"]):
        print(f"{campaign} / {term} | {g['action']} | eligible INR {g['mature']} | eligible clicks {g['clicks']} | total conversions {g['sales']}")
