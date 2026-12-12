#!/usr/bin/env python3
"""Verify the enterprise diagnostics example in an isolated scratch copy."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple


EXPECTED_MIN_3: Set[Tuple[str, str]] = {
    ("read_file", "is-a-directory"),
    ("run_command", "timeout-unbounded-pipe"),
}
EXPECTED_MIN_2: Set[Tuple[str, str]] = EXPECTED_MIN_3 | {
    ("vcf_parse", "genome-build-mismatch"),
}


class VerificationError(RuntimeError):
    """Raised when an expected runbook receipt is not observed."""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Verify the enterprise diagnostics and distill runbook."
    )
    parser.add_argument(
        "--tokn",
        default="tokn",
        help="Path to the TOKN executable (default: tokn)",
    )
    return parser.parse_args()


def run(
    executable: str,
    arguments: Sequence[str],
    cwd: Path,
    env: Dict[str, str],
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [executable, *arguments],
        cwd=str(cwd),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )


def require_success(
    label: str,
    result: subprocess.CompletedProcess[str],
) -> None:
    if result.returncode != 0:
        raise VerificationError(
            f"{label} failed with exit {result.returncode}\n"
            f"stdout:\n{result.stdout}\n"
            f"stderr:\n{result.stderr}"
        )


def candidate_records(payload: Any) -> List[Dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if not isinstance(payload, dict):
        return []
    for key in ("candidates", "promotion_candidates", "promotions", "clusters"):
        value = payload.get(key)
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
    return [payload]


def candidate_pairs(payload: Any) -> Set[Tuple[str, str]]:
    pairs: Set[Tuple[str, str]] = set()
    for record in candidate_records(payload):
        tool = record.get("tool")
        error_class = record.get("error_class") or record.get("error")
        if isinstance(tool, str) and isinstance(error_class, str):
            pairs.add((tool, error_class))
    return pairs


def load_json_output(label: str, result: subprocess.CompletedProcess[str]) -> Any:
    require_success(label, result)
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise VerificationError(
            f"{label} did not emit valid JSON: {exc}\nstdout:\n{result.stdout}"
        ) from exc


def distill(
    executable: str,
    scratch: Path,
    env: Dict[str, str],
    min_domains: int,
    expected: Set[Tuple[str, str]],
) -> str:
    result = run(
        executable,
        [
            "doctor",
            "distill",
            "--repo-root",
            str(scratch),
            "--input",
            "data/fleet-failures.jsonl",
            "--min-domains",
            str(min_domains),
            "--json",
        ],
        scratch,
        env,
    )
    payload = load_json_output(f"distill --min-domains {min_domains}", result)
    records = candidate_records(payload)
    pairs = candidate_pairs(payload)
    if len(records) != len(expected) or pairs != expected:
        raise VerificationError(
            f"distill --min-domains {min_domains} produced {len(records)} candidates "
            f"with pairs {sorted(pairs)!r}; expected {sorted(expected)!r}"
        )
    if ("cite_verify", "unknown-reporter-code") in pairs:
        raise VerificationError("single-domain cite_verify defect was promoted")
    return f"doctor distill --min-domains {min_domains}: {len(records)} candidates"


def make_environment(scratch: Path) -> Dict[str, str]:
    env = dict(os.environ)
    for key in list(env):
        if key.startswith("TOKN_VISION_"):
            env.pop(key, None)
    env.update(
        {
            "TOKN_VISION_LOCAL_ONLY": "1",
            "TOKN_NO_REGISTER": "1",
            "TOKN_NO_UPDATE_CHECK": "1",
            "HOME": str(scratch),
            "USERPROFILE": str(scratch),
            "XDG_CONFIG_HOME": str(scratch / ".config"),
        }
    )
    env.pop("NOSPACE_MODEL_PROVIDER", None)
    env.pop("NOSPACE_MODEL_NAME", None)
    return env


def clean_fail_closed(
    label: str,
    result: subprocess.CompletedProcess[str],
    required_words: Sequence[str],
    required_alternatives: Sequence[str] = (),
) -> str:
    combined = f"{result.stdout}\n{result.stderr}".lower()
    if result.returncode == 0:
        raise VerificationError(f"{label} unexpectedly succeeded")
    missing = [word for word in required_words if word.lower() not in combined]
    alternative_missing = (
        required_alternatives
        and not any(word.lower() in combined for word in required_alternatives)
    )
    if missing or alternative_missing:
        raise VerificationError(
            f"{label} did not provide an actionable refusal; "
            f"missing {missing!r}, alternatives {list(required_alternatives)!r}\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    return f"{label}: refused cleanly (exit {result.returncode})"


def main() -> int:
    args = parse_args()
    example_root = Path(__file__).resolve().parent.parent
    scratch_parent = example_root / "work"
    scratch_parent.mkdir(exist_ok=True)
    scratch: Optional[Path] = None
    receipts: List[str] = []

    try:
        scratch = Path(tempfile.mkdtemp(prefix="verify-", dir=str(scratch_parent)))
        for name in ("data", "org-runbooks", "charts"):
            shutil.copytree(example_root / name, scratch / name)

        env = make_environment(scratch)
        receipts.append(distill(args.tokn, scratch, env, 3, EXPECTED_MIN_3))
        receipts.append(distill(args.tokn, scratch, env, 2, EXPECTED_MIN_2))

        wiki_dir = scratch / ".nospace" / "wikiskill"
        ingest_help = run(
            args.tokn,
            ["wikiskill", "ingest", "--help"],
            scratch,
            env,
        )
        require_success("wikiskill ingest --help", ingest_help)
        supports_explicit_write = "--write" in ingest_help.stdout
        preview_args = [
            "wikiskill",
            "ingest",
            "--source",
            "local",
            "--path",
            "org-runbooks",
            "--wiki-dir",
            ".nospace/wikiskill",
        ]
        if not supports_explicit_write:
            preview_args.append("--dry-run")
        dry_run = run(
            args.tokn,
            preview_args,
            scratch,
            env,
        )
        require_success("wikiskill ingest dry-run", dry_run)
        if wiki_dir.exists():
            raise VerificationError("wikiskill dry-run created .nospace/wikiskill")
        if "3 asserted pattern(s)" not in dry_run.stdout:
            raise VerificationError(
                "wikiskill dry-run did not extract exactly 3 asserted patterns\n"
                f"stdout:\n{dry_run.stdout}"
            )
        receipts.append("wikiskill dry-run: 3 asserted patterns, no files written")

        write_args = [
            "wikiskill",
            "ingest",
            "--source",
            "local",
            "--path",
            "org-runbooks",
            "--wiki-dir",
            ".nospace/wikiskill",
        ]
        if supports_explicit_write:
            write_args.append("--write")
        write_run = run(
            args.tokn,
            write_args,
            scratch,
            env,
        )
        require_success("wikiskill ingest --write", write_run)
        if not wiki_dir.exists():
            raise VerificationError("wikiskill --write did not create the wiki")

        for command in ("status", "index"):
            receipt = run(
                args.tokn,
                ["wikiskill", command, "--wiki-dir", ".nospace/wikiskill"],
                scratch,
                env,
            )
            require_success(f"wikiskill {command}", receipt)
            receipts.append(f"wikiskill {command}: success")

        no_model = run(
            args.tokn,
            [
                "vision",
                "reason",
                "--repo-root",
                str(scratch),
                "--image",
                "charts/thermal-margin.png",
                "--question",
                "Which substation exceeds the 95% thermal alert threshold?",
            ],
            scratch,
            env,
        )
        receipts.append(
            clean_fail_closed(
                "vision missing-local-model",
                no_model,
                ("provider", "model", "local"),
            )
        )

        escaped = run(
            args.tokn,
            [
                "vision",
                "reason",
                "--repo-root",
                str(scratch),
                "--image",
                "../outside.png",
                "--question",
                "Which substation exceeds the 95% thermal alert threshold?",
            ],
            scratch,
            env,
        )
        receipts.append(
            clean_fail_closed(
                "vision path-escape",
                escaped,
                ("image", "path", "outside.png"),
                ("parent-directory", "outside repo", "outside the repo", "repo root"),
            )
        )

        print("PASS: enterprise diagnostics runbook")
        for receipt in receipts:
            print(f"  - {receipt}")
        print("  - scratch cleanup: complete")
        return 0
    except (OSError, subprocess.SubprocessError, VerificationError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    finally:
        if scratch is not None:
            shutil.rmtree(scratch, ignore_errors=True)
        if scratch_parent.exists():
            try:
                scratch_parent.rmdir()
            except OSError:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
