"""Batch PDF export of saved plans for manual or scheduled local execution."""
import argparse
from pathlib import Path

import actions
from reports import saved


def export(folder, ids):
    folder.mkdir(parents=True, exist_ok=True)
    for report_id in ids:
        plan, data = actions.load_plan(report_id)
        path = folder / f"AdPilot-plan-{report_id}-{plan['cutoff']}.pdf"
        path.write_bytes(saved(plan, data))
        print(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("output/pdf"))
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true")
    group.add_argument("--plan", type=int, action="append")
    args = parser.parse_args()
    export(args.out, [p["id"] for p in actions.plans()] if args.all else args.plan)
