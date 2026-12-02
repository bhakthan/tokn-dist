#!/usr/bin/env python3
"""Independent verifier for a TOKN FreeHand coding workspace.

Checks both:
1. Functional correctness — runs the fixture unittest suite independently.
2. FreeHand runtime & audit artifacts — inspects .nospace/freehand/<session>/
   for transcript.json, spill logs (>12 KiB), and audit/context-edits.jsonl.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys


def verify_workspace(
    workspace: pathlib.Path,
    require_spill: bool = False,
    require_adopted_edit: bool = False,
    require_rejected_edit: bool = False,
) -> dict:
    report: dict = {
        "workspace": str(workspace),
        "tests_passed": False,
        "session_dir": None,
        "transcript_items": 0,
        "spill_logs": [],
        "audit_events": [],
        "errors": [],
    }

    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=str(workspace),
        capture_output=True,
        text=True,
        check=False,
    )
    report["tests_passed"] = proc.returncode == 0
    if proc.returncode != 0:
        report["errors"].append(
            f"unittest failed (rc={proc.returncode}):\n{proc.stdout}\n{proc.stderr}"
        )

    fh_root = workspace / ".nospace" / "freehand"
    sessions = sorted(
        [p for p in fh_root.iterdir() if p.is_dir()] if fh_root.exists() else []
    )
    if not sessions:
        report["errors"].append(f"no FreeHand session directory found under {fh_root}")
        return report

    session = sessions[-1]
    report["session_dir"] = str(session)

    transcript_path = session / "transcript.json"
    if not transcript_path.exists():
        report["errors"].append(f"missing {transcript_path}")
    else:
        data = json.loads(transcript_path.read_text(encoding="utf-8"))
        if data.get("version") != 1 or not isinstance(data.get("items"), list):
            report["errors"].append("transcript.json does not match version=1 projection schema")
        else:
            report["transcript_items"] = len(data["items"])

    logs_dir = session / "logs"
    if logs_dir.exists():
        for log_file in sorted(logs_dir.glob("*.log")):
            report["spill_logs"].append(
                {"name": log_file.name, "bytes": log_file.stat().st_size}
            )
    if require_spill and not report["spill_logs"]:
        report["errors"].append("expected at least one >12 KiB spill log in logs/")

    journal_path = session / "audit" / "context-edits.jsonl"
    if journal_path.exists():
        for line in journal_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            report["audit_events"].append(row)

    adopted = [e for e in report["audit_events"] if e.get("event") == "adopted"]
    rejected = [e for e in report["audit_events"] if e.get("event") == "rejected"]

    if require_adopted_edit:
        if not adopted:
            report["errors"].append("expected at least one 'adopted' entry in audit/context-edits.jsonl")
        else:
            shrank = any(e.get("after_tokens", 0) < e.get("before_tokens", 0) for e in adopted)
            if not shrank:
                report["errors"].append("adopted edit did not reduce estimated token count")

    if require_rejected_edit and not rejected:
        report["errors"].append("expected at least one 'rejected' entry in audit/context-edits.jsonl")

    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify a TOKN FreeHand coding workspace")
    parser.add_argument("workspace", type=pathlib.Path, help="Path to the scratch workspace")
    parser.add_argument("--require-spill", action="store_true", help="Require at least one >12 KiB spill log")
    parser.add_argument("--require-adopted-edit", action="store_true", help="Require an adopted transcript edit")
    parser.add_argument("--require-rejected-edit", action="store_true", help="Require a rejected transcript edit")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args()

    report = verify_workspace(
        args.workspace,
        require_spill=args.require_spill,
        require_adopted_edit=args.require_adopted_edit,
        require_rejected_edit=args.require_rejected_edit,
    )

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"Workspace:        {report['workspace']}")
        print(f"Tests passed:     {report['tests_passed']}")
        print(f"Session dir:      {report['session_dir']}")
        print(f"Transcript items: {report['transcript_items']}")
        print(f"Spill logs:       {len(report['spill_logs'])}")
        for s in report["spill_logs"]:
            print(f"  - {s['name']} ({s['bytes']} bytes)")
        print(f"Audit events:     {len(report['audit_events'])}")
        for e in report["audit_events"]:
            print(
                f"  - step={e.get('step')} event={e.get('event')} "
                f"tokens={e.get('before_tokens')}->{e.get('after_tokens')} "
                f"reason={e.get('reason')}"
            )
        if report["errors"]:
            print("\nFAILED:")
            for err in report["errors"]:
                print(f"  * {err}")
        else:
            print("\nVERIFIED OK")

    return 1 if report["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
