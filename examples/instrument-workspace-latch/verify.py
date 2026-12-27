#!/usr/bin/env python3
"""End-to-end offline verifier for TOKN Calm Front Door & Workspace Latch.

Runs strictly with the Python standard library against an installed TOKN binary
(v0.3.174+). Executes Steps 1-6 (baseline & sovereignty status, single-domain
latch, multi-domain corridor latch + prompt non-retention, header-sniffing and
docs/ exclusions, combined --sovereignty DE + latch, and fail-closed errors on
missing/non-directory paths) and ensures no .tokn/ or .nospace/ directories are
left inside the example folder.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run_tokn(
    tokn: str,
    args: list[str],
    log_file: Path,
    *,
    expect_ok: bool = True,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["TOKN_NO_REGISTER"] = "1"
    env["TOKN_NO_UPDATE_CHECK"] = "1"
    env["TOKN_LOG_FILE"] = str(log_file)
    # Isolate ambient shell settings so Steps 1-6 test explicit flags deterministically.
    for key in ("TOKN_SOVEREIGNTY", "TOKN_ASCII"):
        env.pop(key, None)

    proc = subprocess.run(
        [tokn, *args],
        cwd=str(HERE),
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    if expect_ok and proc.returncode != 0:
        raise RuntimeError(
            f"command failed (exit {proc.returncode}): {' '.join(args)}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    if not expect_ok and proc.returncode == 0:
        raise RuntimeError(
            f"command unexpectedly succeeded: {' '.join(args)}\nSTDOUT:\n{proc.stdout}"
        )
    return proc


def parse_json_stdout(proc: subprocess.CompletedProcess[str], label: str) -> dict:
    text = proc.stdout.strip()
    start = text.find("{")
    if start < 0:
        raise RuntimeError(
            f"{label}: expected JSON object in stdout, got:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return json.loads(text[start:])


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify TOKN Calm Front Door & Explicit Workspace Latch walkthrough"
    )
    parser.add_argument(
        "--tokn",
        default=shutil.which("tokn") or "tokn",
        help="Path to tokn binary (defaults to 'tokn' on PATH)",
    )
    parser.add_argument(
        "--keep-work",
        action="store_true",
        help="Keep temporary scratch log directory after verification",
    )
    ns = parser.parse_args()

    had_tokn_dir = (HERE / ".tokn").exists()
    had_nospace_dir = (HERE / ".nospace").exists()
    work = Path(tempfile.mkdtemp(prefix="tokn-latch-verify-"))
    log_file = work / "tokn-verify.log"

    try:
        # Step 0: Preflight binary check
        ver = run_tokn(ns.tokn, ["version"], log_file)
        print(f"[0/6] binary OK: {ver.stdout.splitlines()[0].strip()}")

        # Step 1: Instrument status baseline (noisy-dev-repo) + sovereignty DE (eu-battery)
        p1a = run_tokn(
            ns.tokn,
            ["instrument", "status", "--repo-root", "workspaces/noisy-dev-repo", "--json"],
            log_file,
        )
        s1a = parse_json_stdout(p1a, "status-baseline")
        assert s1a["contract_version"] == "instrument/v1", s1a
        assert s1a["zero_llm"] is True and s1a["offline_ready"] is True, s1a
        assert s1a["sovereignty"]["active"] is False, s1a
        assert s1a["postures"] == ["explore", "instrument", "certified"], s1a
        assert s1a["latch"]["kind"] == "none" and s1a["latch"]["zero_llm"] is True, s1a

        p1b = run_tokn(
            ns.tokn,
            [
                "instrument",
                "status",
                "--sovereignty",
                "DE",
                "--repo-root",
                "workspaces/eu-battery",
                "--json",
            ],
            log_file,
        )
        s1b = parse_json_stdout(p1b, "status-sovereignty-de")
        assert s1b["contract_version"] == "instrument/v1", s1b
        assert s1b["zero_llm"] is True and s1b["offline_ready"] is True, s1b
        assert s1b["sovereignty"]["active"] is True, s1b
        assert s1b["sovereignty"]["policy"]["region"] == "DE", s1b
        assert s1b["sovereignty"]["profile"]["strictness_rank"] == 30, s1b
        assert s1b["latch"]["kind"] == "single" and s1b["latch"]["recommended_domain"] == "batterypass", s1b
        print("[1/6] instrument status verified: instrument/v1 offline, postures, sovereignty=DE rank 30")

        # Step 2: Single-domain latch without prompt hint (forestry-parcel & eu-battery)
        p2a = run_tokn(
            ns.tokn,
            ["instrument", "latch", "workspaces/forestry-parcel", "--json"],
            log_file,
        )
        l2a = parse_json_stdout(p2a, "latch-forestry-parcel")
        assert l2a["contract_version"] == "instrument/v1" and l2a["zero_llm"] is True, l2a
        assert l2a["kind"] == "single" and l2a["recommended_domain"] == "geospatial", l2a
        assert l2a["suggested_command"] == "tokn agent-repl --mode geospatial", l2a
        assert "coastal_canopy.geojson" in l2a["candidates"][0]["matched_files"], l2a

        p2b = run_tokn(
            ns.tokn,
            ["instrument", "latch", "workspaces/eu-battery", "--json"],
            log_file,
        )
        l2b = parse_json_stdout(p2b, "latch-eu-battery-single")
        assert l2b["contract_version"] == "instrument/v1" and l2b["zero_llm"] is True, l2b
        assert l2b["kind"] == "single" and l2b["recommended_domain"] == "batterypass", l2b
        assert l2b["suggested_command"] == "tokn agent-repl --mode batterypass", l2b
        assert "battery_passport.ttl" in l2b["candidates"][0]["matched_files"], l2b
        print("[2/6] single-domain latches verified: geospatial (coastal_canopy.geojson), batterypass (battery_passport.ttl)")

        # Step 3: Multi-domain corridor detection + prompt non-retention
        p3a = run_tokn(
            ns.tokn,
            ["instrument", "latch", "workspaces/tumor-board", "--json"],
            log_file,
        )
        l3a = parse_json_stdout(p3a, "latch-tumor-board-single")
        assert l3a["contract_version"] == "instrument/v1" and l3a["zero_llm"] is True, l3a
        assert l3a["kind"] == "single" and l3a["recommended_domain"] == "genomics", l3a
        assert "sample_variants.vcf" in l3a["candidates"][0]["matched_files"], l3a

        tumor_prompt = "Review DPYD clinical tumor variant panel"
        p3b = run_tokn(
            ns.tokn,
            ["instrument", "latch", "workspaces/tumor-board", "--prompt", tumor_prompt, "--json"],
            log_file,
        )
        l3b = parse_json_stdout(p3b, "latch-tumor-board-corridor")
        assert l3b["contract_version"] == "instrument/v1" and l3b["zero_llm"] is True, l3b
        assert l3b["kind"] == "corridor" and l3b["recommended_domain"] == "precmed", l3b
        assert l3b["corridor"] == ["genomics", "precmed", "oncology"], l3b
        assert l3b["suggested_command"] == "tokn agent-repl --mode precmed", l3b
        assert "DPYD" not in p3b.stdout and "variant panel" not in p3b.stdout, p3b.stdout

        battery_prompt = "Calculate Scope 3 GHG product carbon footprint"
        p3c = run_tokn(
            ns.tokn,
            ["instrument", "latch", "workspaces/eu-battery", "--prompt", battery_prompt, "--json"],
            log_file,
        )
        l3c = parse_json_stdout(p3c, "latch-eu-battery-corridor")
        assert l3c["contract_version"] == "instrument/v1" and l3c["zero_llm"] is True, l3c
        assert l3c["kind"] == "corridor" and l3c["recommended_domain"] == "batterypass", l3c
        assert l3c["corridor"] == ["batterypass", "esg"], l3c
        assert l3c["suggested_command"] == "tokn agent-repl --mode batterypass", l3c
        assert "Calculate" not in p3c.stdout and "product carbon footprint" not in p3c.stdout, p3c.stdout
        print("[3/6] corridor detection verified: genomics->precmed->oncology & batterypass->esg (prompts not retained)")

        # Step 4: Header-sniffing & docs/ exclusion on noisy-dev-repo
        p4a = run_tokn(
            ns.tokn,
            ["instrument", "latch", "workspaces/noisy-dev-repo", "--json"],
            log_file,
        )
        l4a = parse_json_stdout(p4a, "latch-noisy-dev-repo")
        assert l4a["contract_version"] == "instrument/v1" and l4a["zero_llm"] is True, l4a
        assert l4a["kind"] == "none", l4a
        assert not l4a.get("recommended_domain") and not l4a.get("corridor") and not l4a.get("candidates"), l4a

        p4b = run_tokn(
            ns.tokn,
            [
                "instrument",
                "latch",
                "workspaces/noisy-dev-repo",
                "--prompt",
                "Refactor Go service in main.go",
                "--json",
            ],
            log_file,
        )
        l4b = parse_json_stdout(p4b, "latch-noisy-dev-repo-prompt")
        assert l4b["kind"] == "none" and l4b["zero_llm"] is True, l4b
        print("[4/6] noisy-dev-repo decoys verified: MSVC .pdb, vCard .vcf, and docs/batterypass.md all yielded kind=none")

        # Step 5: Combined --sovereignty DE + tumor-board status & corridor latch
        p5a = run_tokn(
            ns.tokn,
            [
                "instrument",
                "status",
                "--sovereignty",
                "DE",
                "--repo-root",
                "workspaces/tumor-board",
                "--json",
            ],
            log_file,
        )
        s5a = parse_json_stdout(p5a, "status-de-tumor-board")
        assert s5a["sovereignty"]["active"] is True and s5a["sovereignty"]["policy"]["region"] == "DE", s5a
        assert s5a["latch"]["kind"] == "single" and s5a["latch"]["recommended_domain"] == "genomics", s5a

        p5b = run_tokn(
            ns.tokn,
            [
                "instrument",
                "latch",
                "workspaces/tumor-board",
                "--sovereignty",
                "DE",
                "--prompt",
                tumor_prompt,
                "--json",
            ],
            log_file,
        )
        l5b = parse_json_stdout(p5b, "latch-de-tumor-board")
        assert l5b["kind"] == "corridor" and l5b["recommended_domain"] == "precmed", l5b
        assert l5b["corridor"] == ["genomics", "precmed", "oncology"], l5b
        print("[5/6] combined --sovereignty DE + corridor latch verified")

        # Step 6: Fail-closed on non-existent workspace & non-directory file target
        run_tokn(
            ns.tokn,
            ["instrument", "latch", "workspaces/does-not-exist", "--json"],
            log_file,
            expect_ok=False,
        )
        run_tokn(
            ns.tokn,
            ["instrument", "latch", "workspaces/forestry-parcel/coastal_canopy.geojson", "--json"],
            log_file,
            expect_ok=False,
        )
        print("[6/6] fail-closed error exits verified for missing directory and non-directory path")

        if not had_tokn_dir and (HERE / ".tokn").exists():
            raise RuntimeError(f"unexpected .tokn directory created in {HERE}")
        if not had_nospace_dir and (HERE / ".nospace").exists():
            raise RuntimeError(f"unexpected .nospace directory created in {HERE}")

        print("\nALL 6 WORKSPACE LATCH STEPS VERIFIED SUCCESSFULLY.")
        return 0
    finally:
        if ns.keep_work:
            print(f"Kept scratch directory: {work}")
        else:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
