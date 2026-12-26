#!/usr/bin/env python3
"""End-to-end offline verifier for TOKN Enterprise Data Analytics CSV walkthrough.

Runs strictly with the Python standard library against an installed TOKN binary
(v0.3.173+). Creates an isolated scratch work directory, executes all 8 offline
steps (Apache Ossie -> 4-graph DataBridge publish -> local SPARQL + SSRF block
-> Intent Resolution -> L0-L3 skills + lint -> Data-Native CSV SQL execution +
mutation block -> Lineage verify & reassess -> Independent Self-Judge fail,
pass & tamper detection -> Governed Domain RSI knowledge/skill split), verifies
every receipt, and removes its scratch directory on exit.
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


def run_tokn(tokn: str, args: list[str], expect_ok: bool = True) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["TOKN_NO_REGISTER"] = "1"
    env["TOKN_NO_UPDATE_CHECK"] = "1"
    # Ensure CRSI L2+ is active for local verification even if CI env vars are set in shell.
    for k in ("CI", "GITHUB_ACTIONS", "TF_BUILD", "GITLAB_CI", "TOKN_CRSI_DISABLE", "TOKN_CRSI_AUTONOMY"):
        env.pop(k, None)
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
        raise RuntimeError(f"{label}: expected JSON object in stdout, got:\n{proc.stdout}")
    return json.loads(text[start:])


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify TOKN Enterprise Data Analytics CSV walkthrough")
    parser.add_argument("--tokn", default=shutil.which("tokn") or "tokn", help="Path to tokn binary")
    parser.add_argument("--keep-work", action="store_true", help="Keep scratch work directory after run")
    ns = parser.parse_args()

    # Step 0: Preflight binary check
    ver = run_tokn(ns.tokn, ["version"])
    print(f"[0/8] binary OK: {ver.stdout.splitlines()[0].strip()}")

    work = Path(tempfile.mkdtemp(prefix="tokn-dea-verify-"))
    try:
        state = str(work / "state.json")
        art_dir = str(work / "artifacts")
        crsi_dir = str(work / "crsi")

        # Step 1: Stage Apache Ossie bundle (must remain invisible to published readers)
        p1 = run_tokn(ns.tokn, [
            "data-analytics", "bridge", "load-ossie", str(HERE / "semantic"),
            "--domain", "finrisk", "--state", state, "--json",
        ])
        s1 = parse_json_stdout(p1, "stage-ossie")
        assert s1["published_revision"] == 0 and s1["staged_dirty"] is True, s1
        assert s1["metrics"] == 0 and s1["concepts"] == 0, s1

        # Publish atomically (Phase 2)
        p2 = run_tokn(ns.tokn, [
            "data-analytics", "bridge", "publish",
            "--by", "analyst", "--summary", "Northstar v1", "--state", state, "--json",
        ])
        s2 = parse_json_stdout(p2, "publish")
        assert s2["published_revision"] == 1 and s2["staged_dirty"] is False, s2
        assert s2["concepts"] == 4 and s2["datasets"] == 2 and s2["metrics"] == 1 and s2["joins"] == 1, s2
        assert s2["rdf_quad_count"] > 0, s2
        print(f"[1/8] DataBridge published rev={s2['published_revision']} (concepts={s2['concepts']}, datasets={s2['datasets']}, metrics={s2['metrics']}, quads={s2['rdf_quad_count']})")

        # Step 2: Local SPARQL query + SSRF SERVICE refusal
        sparql = (
            "SELECT ?label WHERE { GRAPH <urn:tokn:databridge:logical> { "
            "?s <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <urn:tokn:databridge:LogicalMetric> . "
            "?s <http://www.w3.org/2000/01/rdf-schema#label> ?label } }"
        )
        p_sq = run_tokn(ns.tokn, ["data-analytics", "bridge", "query", sparql, "--state", state, "--json"])
        sq = parse_json_stdout(p_sq, "sparql")
        assert sq["row_count"] == 1 and sq["rows"][0]["label"] == "gaap_revenue", sq
        run_tokn(
            ns.tokn,
            ["data-analytics", "bridge", "query", "SELECT * WHERE { SERVICE <http://127.0.0.1:9/sparql> { ?s ?p ?o } }", "--state", state],
            expect_ok=False,
        )
        print("[2/8] Local SPARQL returned gaap_revenue; federated SERVICE SSRF blocked fail-closed")

        # Step 3: Intent Resolution + L0-L3 Hierarchical Skills
        p_int = run_tokn(ns.tokn, [
            "data-analytics", "resolve", "Compare GAAP Revenue by region",
            "--domain", "finrisk", "--state", state, "--json",
        ])
        intent = parse_json_stdout(p_int, "resolve")
        assert intent["metric_status"] == "hit" and intent["primary_metrics"][0]["name"] == "gaap_revenue", intent
        p_sk = run_tokn(ns.tokn, [
            "data-analytics", "skills", "Diagnose GAAP revenue anomaly by region",
            "--domain", "finrisk", "--lint", "--json",
        ])
        sk = parse_json_stdout(p_sk, "skills")
        assert sk["l0"] == ["data-intent-router"] and sk["l1"] == ["analysis-plan-builder"], sk
        assert len(sk.get("boundary_warnings") or {}) == 0, sk
        print(f"[3/8] Intent resolved ({intent['task_family']} -> {intent['primary_metrics'][0]['name']}); L0-L3 plan clean")

        # Step 4: Actual Data-Native CSV SQL execution (cohort -> daily series -> Mar 10 slices + blocked DELETE)
        p_c = run_tokn(ns.tokn, [
            "data-analytics", "exec",
            "--source", f"csv:{HERE / 'data'}",
            "--sql-file", str(HERE / "queries" / "01_cohort.sql"),
            "--artifacts", art_dir,
            "--label", "cohort_valid_accounts",
            "--rule-keys", "rule:valid_account",
            "--dataset-keys", "accounts",
            "--json",
        ])
        cohort = parse_json_stdout(p_c, "exec-cohort")
        assert cohort["total_row_count"] == 7 and cohort["sha256"] and Path(cohort["file_path"]).is_file(), cohort

        p_d = run_tokn(ns.tokn, [
            "data-analytics", "exec",
            "--source", f"csv:{HERE / 'data'}",
            "--sql-file", str(HERE / "queries" / "02_daily_region_revenue.sql"),
            "--artifacts", art_dir,
            "--label", "daily_gaap_revenue",
            "--parent-ids", cohort["id"],
            "--dataset-keys", "orders,accounts",
            "--json",
        ])
        daily = parse_json_stdout(p_d, "exec-daily")
        assert daily["total_row_count"] == 4, daily
        # Confirm exact March 10 total = 96000
        mar10 = [r for r in daily["preview_rows"] if r[0] == "2026-03-10"]
        assert len(mar10) == 1 and int(mar10[0][2]) == 96000, daily

        p_m = run_tokn(ns.tokn, [
            "data-analytics", "exec",
            "--source", f"csv:{HERE / 'data'}",
            "--sql-file", str(HERE / "queries" / "03_march10_slices.sql"),
            "--artifacts", art_dir,
            "--label", "march10_slices",
            "--parent-ids", daily["id"],
            "--dataset-keys", "orders,accounts",
            "--json",
        ])
        slices_art = parse_json_stdout(p_m, "exec-slices")
        assert slices_art["total_row_count"] == 4 and int(slices_art["preview_rows"][0][3]) == 62000, slices_art

        # Unrelated event lookup (should remain VALID when rule:valid_account changes)
        p_ev = run_tokn(ns.tokn, [
            "data-analytics", "exec",
            "--source", f"csv:{HERE / 'data'}",
            "--sql", "SELECT event_id, event_name, event_date FROM renewal_events ORDER BY event_date",
            "--artifacts", art_dir,
            "--label", "renewal_events_ref",
            "--dataset-keys", "renewal_events",
            "--json",
        ])
        ev_art = parse_json_stdout(p_ev, "exec-events")
        assert ev_art["total_row_count"] == 2, ev_art

        # Mutating DELETE SQL must fail closed
        run_tokn(
            ns.tokn,
            [
                "data-analytics", "exec",
                "--source", f"csv:{HERE / 'data'}",
                "--sql-file", str(HERE / "queries" / "04_blocked_mutation.sql"),
                "--artifacts", art_dir,
            ],
            expect_ok=False,
        )
        print(f"[4/8] Executed 4 real CSV SQL queries (Mar 10 GAAP=96000, North/Enterprise=62000); DELETE blocked fail-closed")

        # Step 5: Lineage SHA-256 verification & topological reassessment
        p_lv = run_tokn(ns.tokn, ["data-analytics", "lineage", "verify", "--artifacts", art_dir, "--json"])
        lv = parse_json_stdout(p_lv, "lineage-verify")
        assert lv["total"] == 4 and lv["verified"] == 4 and lv["failed"] == 0, lv

        p_lr = run_tokn(ns.tokn, [
            "data-analytics", "lineage", "reassess", "rule:valid_account",
            "--kind", "rule", "--artifacts", art_dir, "--json",
        ])
        lr = parse_json_stdout(p_lr, "lineage-reassess")
        assert lr["recompute_order"] == [cohort["id"], daily["id"], slices_art["id"]], lr
        assert lr["valid_artifacts"] == [ev_art["id"]], lr
        print(f"[5/8] Lineage verified 4/4 CSV SHA-256 hashes; rule:valid_account reassess marks 3 stale & keeps 1 ref valid")

        # Step 6: Independent Self-Judge (FAIL on bad delivery -> PASS on good delivery)
        p_bad = run_tokn(
            ns.tokn,
            [
                "data-analytics", "judge", str(HERE / "audits" / "audit_fail.json"),
                "--artifacts", art_dir, "--fail-on-reject", "--json",
            ],
            expect_ok=False,
        )
        bad_rep = parse_json_stdout(p_bad, "judge-fail")
        assert bad_rep["passed"] is False and len(bad_rep["findings"]) >= 3, bad_rep

        p_good = run_tokn(ns.tokn, [
            "data-analytics", "judge", str(HERE / "audits" / "audit_pass.json"),
            "--artifacts", art_dir, "--fail-on-reject", "--json",
        ])
        good_rep = parse_json_stdout(p_good, "judge-pass")
        assert good_rep["passed"] is True and good_rep["score"] == 1.0, good_rep
        assert all(v["status"] == "met" for v in good_rep["verdicts"]), good_rep
        print(f"[6/8] Self-Judge rejected bad delivery ({len(bad_rep['findings'])} findings) and passed verified delivery (score=1.000)")

        # Step 7: Tamper 1 byte in materialized CSV -> Self-Judge must catch P0 SHA-256 mismatch
        tampered = Path(slices_art["file_path"])
        tampered.write_bytes(tampered.read_bytes() + b" ")
        p_tamp = run_tokn(
            ns.tokn,
            [
                "data-analytics", "judge", str(HERE / "audits" / "audit_pass.json"),
                "--artifacts", art_dir, "--fail-on-reject", "--json",
            ],
            expect_ok=False,
        )
        tamp_rep = parse_json_stdout(p_tamp, "judge-tamper")
        assert tamp_rep["passed"] is False and any(f["severity"] == "P0" for f in tamp_rep["findings"]), tamp_rep
        print("[7/8] Tamper detection confirmed: 1-byte CSV modification triggered P0 Self-Judge rejection")

        # Step 8: Governed Domain RSI (Knowledge vs. Skill separation)
        p_scr = run_tokn(ns.tokn, [
            "data-analytics", "rsi", "screen",
            "--type", "metric_caliber", "--subject", "gaap_revenue",
            "--fact", "Exclude intercompany transfers", "--evidence", "turn:6",
            "--domain", "finrisk", "--confidence", "0.92", "--state", state, "--json",
        ])
        scr = parse_json_stdout(p_scr, "rsi-screen")
        assert scr["resolution"] == "PENDING_REVIEW" and scr["status"] == "pending", scr

        # Leaky skill with fenced SQL + fact_orders must be rejected
        p_leak = run_tokn(
            ns.tokn,
            [
                "data-analytics", "rsi", "propose",
                "--domain", "finrisk", "--skill", "leaky-skill",
                "--file", str(HERE / "skills" / "leaky-skill.md"),
                "--approver", "risk-lead", "--judge-passed", "--verified",
                "--crsi-dir", crsi_dir, "--json",
            ],
            expect_ok=False,
        )
        leak = parse_json_stdout(p_leak, "rsi-leaky")
        assert leak["accepted"] is False and leak["rejected_reason"] == "knowledge_leakage_in_skill", leak

        # Clean procedural skill with approver + judge-passed + verified records into crsi
        p_ok = run_tokn(ns.tokn, [
            "data-analytics", "rsi", "propose",
            "--domain", "finrisk", "--skill", "cohort-check",
            "--file", str(HERE / "skills" / "cohort-check.md"),
            "--hypothesis", "Materialize cohort before regional slicing",
            "--approver", "risk-lead", "--judge-passed", "--verified",
            "--crsi-dir", crsi_dir, "--json",
        ])
        ok_rsi = parse_json_stdout(p_ok, "rsi-ok")
        assert ok_rsi["zone"] == "guarded" and ok_rsi["accepted"] is True and ok_rsi["recorded"] is True, ok_rsi
        print("[8/8] Governed Domain RSI verified: settlement PENDING_REVIEW, leaky SQL skill rejected, clean skill recorded to crsi")

        print("\nALL 8 STEPS VERIFIED SUCCESSFULLY.")
        return 0
    finally:
        if ns.keep_work:
            print(f"Kept scratch directory: {work}")
        else:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
