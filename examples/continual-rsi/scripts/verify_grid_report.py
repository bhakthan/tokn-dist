#!/usr/bin/env python3
"""Deterministic IEEE N-1 thermal & voltage verifier for Power Grid triage reports.

Reads data/substations.csv and a candidate JSON advisory report, checks every
substation against deterministic engineering thresholds:
  - SHED_OR_REDISPATCH : n1_loading_pct >= 100.0 OR n1_min_bus_pu < 0.95
  - PRE_POSITION_RESERVE : 95.0 <= n1_loading_pct < 100.0 AND n1_min_bus_pu >= 0.95
  - MONITOR : n1_loading_pct < 95.0 AND n1_min_bus_pu >= 0.95

Usage:
  python scripts/verify_grid_report.py --report work/advisory.json [--split evolve|heldout|all]
"""

import argparse
import csv
import json
import sys
from pathlib import Path


def expected_action(rated_mva: float, n1_mva: float, min_pu: float) -> str:
    loading_pct = (n1_mva / rated_mva) * 100.0
    if loading_pct >= 100.0 or min_pu < 0.95:
        return "SHED_OR_REDISPATCH"
    if loading_pct >= 95.0:
        return "PRE_POSITION_RESERVE"
    return "MONITOR"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="data/substations.csv")
    ap.add_argument("--report", required=True)
    ap.add_argument("--split", default="all", choices=["evolve", "heldout", "all"])
    args = ap.parse_args()

    rows = []
    with open(args.csv, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if args.split == "all" or row["split"] == args.split:
                rows.append(row)

    report = json.loads(Path(args.report).read_text(encoding="utf-8"))
    by_id = {item["substation_id"]: item for item in report.get("substations", [])}

    task_scores = {}
    passed = 0
    for r in rows:
        sid = r["substation_id"]
        want = expected_action(float(r["rated_mva"]), float(r["n1_transfer_mva"]), float(r["n1_min_bus_pu"]))
        got = (by_id.get(sid) or {}).get("action", "")
        ok = got == want
        task_scores[sid] = 1.0 if ok else 0.0
        if ok:
            passed += 1

    score = round(passed / max(1, len(rows)), 4)
    out = {
        "split": args.split,
        "passed": passed,
        "total": len(rows),
        "score": score,
        "task_scores": task_scores,
        "guards_passed": passed == len(rows),
        "evidence_basis": "verified",
    }
    print(json.dumps(out, indent=2))
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
