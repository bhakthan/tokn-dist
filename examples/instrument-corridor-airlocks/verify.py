#!/usr/bin/env python3
"""Offline verifier for examples/instrument-corridor-airlocks.

Python 3.9+, standard library only. Exercises the real `tokn` binary inside an
isolated temporary directory (never writes `.tokn/`, `.nospace/`, or `work/`
inside the example directory or touches your real TOKN_HOME):

  - Step 1: Validates all 4 synthetic EnvelopeBundle fixtures structurally
  - Step 2: Seals Corridor A (clinical_corridor.json) to HTML+JSON, verifies
            both offline, asserts Corridor Handoff History + DE/FR floors +
            Privacy / Redaction Disclosure + PHI taint, and checks HTML tamper detection
  - Step 3: Seals clinical_corridor_laundered.json and runs `instrument diff
            --fail-on-regression`, asserting non-zero exit and all 3 regressions
            (PHI taint laundering, FR sovereignty drop, certified -> explore)
  - Step 4: Seals Corridor B (battery_esg_corridor.json, explicit 0.0 cap +
            EXPORT_CONTROL + EU) and battery_esg_cap_stripped.json, asserting
            `0.00` vs `unset` and non-zero exit with "confidence cap removed in candidate"
  - Step 5: Plans Corridor A, Corridor B, and Step 7 Challenge chains offline via
            `tokn chain plan --json`
  - Bonus:  Runs `tokn instrument status`, `tokn instrument keygen`, and an
            Ed25519-signed seal + verify round-trip

Usage:
  python3 verify.py [--tokn /path/to/tokn]

Exit status is 0 only when every check passes.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

EXAMPLE_DIR = Path(__file__).resolve().parent
BUNDLES_DIR = EXAMPLE_DIR / "bundles"

SCRUBBED_ENV_KEYS = (
    "TOKN_ALLOWED_PROVIDERS",
    "TOKN_SOVEREIGNTY",
    "TOKN_SOVEREIGNTY_ALLOW_HOSTS",
    "TOKN_SOVEREIGNTY_LOCKED",
    "TOKN_SOVEREIGNTY_REGION",
    "TOKN_AIR_GAP",
    "NOSPACE_AIR_GAP",
    "TOKN_OFFLINE",
    "TOKN_NO_ACTING_LOCK",
    "TOKN_ASCII",
    "OPENAI_BASE_URL",
    "OPENAI_API_BASE",
)


def resolve_tokn(explicit: str) -> str:
    if explicit:
        return explicit
    found = shutil.which("tokn")
    if not found:
        sys.stderr.write(
            "tokn was not found on PATH. Install from "
            "https://github.com/bhakthan/tokn-dist/releases/latest or pass --tokn <path>.\n"
        )
        raise SystemExit(2)
    return found


def make_env(tokn_home: Path) -> Dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in SCRUBBED_ENV_KEYS}
    env["TOKN_HOME"] = str(tokn_home)
    env["TOKN_NO_REGISTER"] = "1"
    env["TOKN_NO_UPDATE_CHECK"] = "1"
    return env


def run_tokn(tokn: str, args: Sequence[str], cwd: Path, env: Dict[str, str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [tokn, *args],
        cwd=str(cwd),
        env=env,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        timeout=60,
    )


def parse_json_output(raw: str) -> Dict[str, Any]:
    text = raw.strip()
    start = text.find("{")
    if start < 0:
        raise ValueError(f"no JSON object found in output: {raw[:200]!r}")
    return json.loads(text[start:])


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify instrument corridor airlocks & postures offline.")
    parser.add_argument("--tokn", default="", help="Path to tokn binary (default: search PATH)")
    ns = parser.parse_args()
    tokn = resolve_tokn(ns.tokn)

    results: List[Tuple[bool, str, str]] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        results.append((bool(ok), name, detail))

    # Step 1: Validate fixture bundles structurally before sealing
    bundle_files = (
        "clinical_corridor.json",
        "clinical_corridor_laundered.json",
        "battery_esg_corridor.json",
        "battery_esg_cap_stripped.json",
    )
    loaded_bundles: Dict[str, Dict[str, Any]] = {}
    for fname in bundle_files:
        fpath = BUNDLES_DIR / fname
        exists = fpath.is_file()
        check(f"fixture exists: {fname}", exists, str(fpath))
        if exists:
            loaded_bundles[fname] = json.loads(fpath.read_text(encoding="utf-8"))

    if "clinical_corridor.json" in loaded_bundles:
        b = loaded_bundles["clinical_corridor.json"]
        cor = b.get("corridor", {})
        envs = b.get("envelopes", [])
        check(
            "Step 1a clinical_corridor.json encodes 3-turn rw/oncology/precmed corridor with PHI, DE+FR, 0.60, certified",
            b.get("contract_version") == "instrument/v1"
            and b.get("posture") == "certified"
            and len(envs) == 3
            and all(e.get("contract_version") == "instrument/v1" and bool(e.get("mode")) for e in envs)
            and cor.get("taints") == ["PHI"]
            and cor.get("region_floors") == ["DE", "FR"]
            and cor.get("cap_set") is True
            and cor.get("effective_cap") == 0.6
            and len(cor.get("handoffs", [])) == 3,
            str(cor),
        )

    if "battery_esg_corridor.json" in loaded_bundles:
        b = loaded_bundles["battery_esg_corridor.json"]
        cor = b.get("corridor", {})
        envs = b.get("envelopes", [])
        check(
            "Step 1b battery_esg_corridor.json encodes explicit 0.0 cap + EXPORT_CONTROL + EU",
            b.get("contract_version") == "instrument/v1"
            and cor.get("taints") == ["EXPORT_CONTROL"]
            and cor.get("region_floors") == ["EU"]
            and cor.get("cap_set") is True
            and cor.get("effective_cap") == 0.0
            and bool(cor.get("cap_source"))
            and len(envs) == 3
            and envs[-1].get("epistemic", {}).get("confidence_cap") == 0.0
            and bool(envs[-1].get("epistemic", {}).get("cap_source")),
            str(cor),
        )

    with tempfile.TemporaryDirectory(prefix="tokn-corridor-verify-") as tmp:
        root = Path(tmp)
        home = root / "home"
        repo = root / "repo"
        work = root / "work"
        (home / "config").mkdir(parents=True)
        (repo / ".nospace").mkdir(parents=True)
        work.mkdir(parents=True)
        env = make_env(home)

        # Offline status preflight
        cp = run_tokn(tokn, ["instrument", "status", "--repo-root", str(repo), "--json"], repo, env)
        check("instrument status exits 0 offline", cp.returncode == 0, cp.stderr.strip())
        if cp.returncode == 0:
            st = parse_json_output(cp.stdout)
            check(
                "instrument status confirms zero_llm, offline_ready, and 3 postures",
                st.get("zero_llm") is True
                and st.get("offline_ready") is True
                and st.get("postures") == ["explore", "instrument", "certified"],
                str(st),
            )

        # Step 2: Seal Corridor A (HTML + JSON) and verify offline
        corridor_a_base = work / "corridor_a"
        cp = run_tokn(
            tokn,
            [
                "instrument",
                "seal",
                "--input",
                str(BUNDLES_DIR / "clinical_corridor.json"),
                "--out",
                str(corridor_a_base),
                "--format",
                "both",
                "--title",
                "Clinical Oncology Corridor (DE + FR)",
                "--force",
                "--json",
            ],
            repo,
            env,
        )
        check("Step 2 seal clinical_corridor.json exits 0", cp.returncode == 0, cp.stderr.strip())
        corridor_a_html = work / "corridor_a.html"
        corridor_a_json = work / "corridor_a.json"
        if cp.returncode == 0:
            seal_rep = parse_json_output(cp.stdout)
            check(
                "Step 2 seal reports sha256-tamper-evident and both output paths",
                seal_rep.get("integrity_kind") == "sha256-tamper-evident"
                and corridor_a_html.is_file()
                and corridor_a_json.is_file(),
                str(seal_rep),
            )

        for label, target in (("HTML", corridor_a_html), ("JSON", corridor_a_json)):
            cp_v = run_tokn(tokn, ["instrument", "verify", str(target), "--json"], repo, env)
            check(f"Step 2 verify Corridor A {label} exits 0", cp_v.returncode == 0, cp_v.stderr.strip())
            if cp_v.returncode == 0:
                vr = parse_json_output(cp_v.stdout)
                check(
                    f"Step 2 Corridor A {label} valid with 3 turns, 1 detent, PHI taint",
                    vr.get("valid") is True
                    and vr.get("turn_count") == 3
                    and vr.get("detent_count") == 1
                    and "PHI" in vr.get("taints", []),
                    str(vr),
                )

        if corridor_a_html.is_file():
            raw_bytes = corridor_a_html.read_bytes()
            check("Step 2 Corridor A HTML emits LF-only line endings", b"\r" not in raw_bytes)
            html_text = raw_bytes.decode("utf-8")
            handoff_match = re.search(
                r'aria-label="Corridor Handoff History".*?</section>',
                html_text,
                re.DOTALL,
            )
            handoff_section = handoff_match.group(0) if handoff_match else ""
            check(
                "Step 2 HTML renders Corridor Handoff History with genomics -> precmed -> oncology -> rw",
                bool(handoff_section)
                and "genomics → precmed" in handoff_section
                and "precmed → oncology" in handoff_section
                and "oncology → rw" in handoff_section,
                handoff_section[:300],
            )
            check(
                "Step 2 HTML renders DE and FR sovereignty floors in handoff history",
                "DE" in handoff_section and "FR" in handoff_section,
                handoff_section[:300],
            )
            check(
                "Step 2 HTML renders Privacy / Redaction Disclosure, Taint PHI, and 0.60 cap",
                "Privacy / Redaction Disclosure" in html_text
                and "fields redacted" in html_text
                and "active taints disclosed" in html_text
                and "Taint · PHI" in html_text
                and "0.60" in html_text,
            )

            # Tamper detection test
            tampered_html = work / "corridor_a_tampered.html"
            tampered_html.write_text(
                html_text.replace("Clinical Oncology Corridor (DE + FR)", "Clinical Oncology Corridor (Tampered)", 1),
                encoding="utf-8",
            )
            cp_tamper = run_tokn(tokn, ["instrument", "verify", str(tampered_html), "--json"], repo, env)
            check("Step 2 tampered Corridor A HTML exits non-zero", cp_tamper.returncode != 0)
            if cp_tamper.stdout.strip():
                vr_t = parse_json_output(cp_tamper.stdout)
                check("Step 2 tampered HTML verdict is valid=false", vr_t.get("valid") is False, str(vr_t))

        # Step 3: Seal clinical_corridor_laundered.json & fail on 3 regressions
        corridor_a_laundered_base = work / "corridor_a_laundered"
        cp = run_tokn(
            tokn,
            [
                "instrument",
                "seal",
                "--input",
                str(BUNDLES_DIR / "clinical_corridor_laundered.json"),
                "--out",
                str(corridor_a_laundered_base),
                "--format",
                "both",
                "--title",
                "Clinical Oncology Corridor (Laundered)",
                "--force",
                "--json",
            ],
            repo,
            env,
        )
        check("Step 3 seal clinical_corridor_laundered.json exits 0", cp.returncode == 0, cp.stderr.strip())
        corridor_a_laundered_json = work / "corridor_a_laundered.json"
        corridor_a_laundered_html = work / "corridor_a_laundered.html"

        cp_diff_json = run_tokn(
            tokn,
            ["instrument", "diff", str(corridor_a_json), str(corridor_a_laundered_json), "--json"],
            repo,
            env,
        )
        check("Step 3 diff JSON (without --fail-on-regression) exits 0", cp_diff_json.returncode == 0, cp_diff_json.stderr.strip())
        if cp_diff_json.returncode == 0:
            diff_a = parse_json_output(cp_diff_json.stdout)
            regs_a = " | ".join(diff_a.get("regressions", []))
            delta_a = diff_a.get("delta", {})
            check(
                "Step 3 diff detects PHI taint laundering, FR residency drop, and certified -> explore posture weakening",
                diff_a.get("has_regression") is True
                and "PHI" in delta_a.get("dropped_taints", [])
                and "FR" in delta_a.get("dropped_sovereignty_regions", [])
                and delta_a.get("posture_changed") == "certified → explore"
                and "taint laundering" in regs_a
                and "sovereignty region dropped: FR" in regs_a
                and "posture weakened: certified → explore" in regs_a,
                str(diff_a.get("regressions")),
            )

        cp_diff_fail = run_tokn(
            tokn,
            [
                "instrument",
                "diff",
                str(corridor_a_html),
                str(corridor_a_laundered_html),
                "--fail-on-regression",
            ],
            repo,
            env,
        )
        combined_a = cp_diff_fail.stdout + "\n" + cp_diff_fail.stderr
        check(
            "Step 3 HTML diff --fail-on-regression exits non-zero and prints all 3 regressions",
            cp_diff_fail.returncode != 0
            and "taint laundering: upstream taints dropped: PHI" in combined_a
            and "sovereignty region dropped: FR" in combined_a
            and "posture weakened: certified → explore" in combined_a,
            combined_a.strip(),
        )

        # Step 4: Seal Corridor B (explicit 0.0 cap) & cap-stripped candidate
        corridor_b_base = work / "corridor_b"
        corridor_b_stripped_base = work / "corridor_b_stripped"
        cp_b = run_tokn(
            tokn,
            [
                "instrument",
                "seal",
                "--input",
                str(BUNDLES_DIR / "battery_esg_corridor.json"),
                "--out",
                str(corridor_b_base),
                "--format",
                "both",
                "--title",
                "EU Battery Passport & Export Control Corridor",
                "--force",
                "--json",
            ],
            repo,
            env,
        )
        cp_b_strip = run_tokn(
            tokn,
            [
                "instrument",
                "seal",
                "--input",
                str(BUNDLES_DIR / "battery_esg_cap_stripped.json"),
                "--out",
                str(corridor_b_stripped_base),
                "--format",
                "both",
                "--title",
                "EU Battery Passport (Cap Stripped)",
                "--force",
                "--json",
            ],
            repo,
            env,
        )
        check("Step 4 seal Corridor B & stripped bundles exit 0", cp_b.returncode == 0 and cp_b_strip.returncode == 0)
        corridor_b_html = work / "corridor_b.html"
        corridor_b_json = work / "corridor_b.json"
        corridor_b_stripped_json = work / "corridor_b_stripped.json"

        cp_vb = run_tokn(tokn, ["instrument", "verify", str(corridor_b_html), "--json"], repo, env)
        check("Step 4 verify Corridor B HTML exits 0", cp_vb.returncode == 0, cp_vb.stderr.strip())
        if corridor_b_html.is_file():
            html_b = corridor_b_html.read_text(encoding="utf-8")
            check(
                "Step 4 Corridor B HTML renders explicit 0.00 cap, EXPORT_CONTROL taint, EU sovereignty, and handoffs",
                "Corridor Handoff History" in html_b
                and "batterypass → esg" in html_b
                and "esg → tradecomp" in html_b
                and "0.72 → 0.00" in html_b
                and "unverified_supplier_declaration" in html_b
                and "Taint · EXPORT_CONTROL" in html_b
                and "Sovereignty · EU" in html_b,
            )

        cp_diff_b_json = run_tokn(
            tokn,
            ["instrument", "diff", str(corridor_b_json), str(corridor_b_stripped_json), "--json"],
            repo,
            env,
        )
        check("Step 4 diff Corridor B JSON exits 0 without fail flag", cp_diff_b_json.returncode == 0, cp_diff_b_json.stderr.strip())
        if cp_diff_b_json.returncode == 0:
            diff_b = parse_json_output(cp_diff_b_json.stdout)
            base_b = diff_b.get("baseline", {})
            cand_b = diff_b.get("candidate", {})
            check(
                "Step 4 diff preserves explicit 0.0 (cap_set=true) vs unset (cap_set omitted/false) and flags confidence cap removed",
                diff_b.get("has_regression") is True
                and base_b.get("confidence_cap_set") is True
                and base_b.get("min_confidence_cap") == 0
                and not cand_b.get("confidence_cap_set", False)
                and "confidence cap removed in candidate" in diff_b.get("regressions", []),
                str(diff_b),
            )

        cp_diff_b_fail = run_tokn(
            tokn,
            [
                "instrument",
                "diff",
                str(corridor_b_json),
                str(corridor_b_stripped_json),
                "--fail-on-regression",
            ],
            repo,
            env,
        )
        combined_b = cp_diff_b_fail.stdout + "\n" + cp_diff_b_fail.stderr
        check(
            "Step 4 diff --fail-on-regression exits non-zero with 'confidence cap removed in candidate'",
            cp_diff_b_fail.returncode != 0 and "confidence cap removed in candidate" in combined_b,
            combined_b.strip(),
        )

        # Step 5 & Step 7: Offline chain plan verification
        cp_plan_a = run_tokn(
            tokn,
            [
                "chain",
                "plan",
                "--repo-root",
                str(repo),
                "--json",
                "/genomics inspect BRCA1 variant; then /precmed check DPYD pharmacogenomics; "
                "then /oncology review cohort eligibility; then /freehand summarize pipeline script",
            ],
            repo,
            env,
        )
        check("Step 5 chain plan Corridor A exits 0", cp_plan_a.returncode == 0, cp_plan_a.stderr.strip())
        if cp_plan_a.returncode == 0:
            plan_a = parse_json_output(cp_plan_a.stdout)
            tr_a = plan_a.get("transitions", [])
            gates_a = [g for t in tr_a for g in t.get("corridor_gates", [])]
            steps_a = plan_a.get("steps", [])
            check(
                "Step 5 Corridor A chain plans 4 steps with 2 typed_corridor matches + fenced /freehand",
                plan_a.get("step_count") == 4
                and plan_a.get("corridor_matches") == 2
                and "clinical_variant_handoff" in gates_a
                and "clinical_genomic_handoff" in gates_a
                and len(steps_a) == 4
                and steps_a[3].get("mode") == "freehand"
                and steps_a[3].get("routing") == "explicit_mode",
                str(plan_a),
            )

        cp_plan_b = run_tokn(
            tokn,
            [
                "chain",
                "plan",
                "--repo-root",
                str(repo),
                "--json",
                "/batterypass validate cathode chemistry; then /esg check Scope 3 GHG declaration; "
                "then /tradecomp classify export control",
            ],
            repo,
            env,
        )
        check("Step 5 chain plan Corridor B exits 0", cp_plan_b.returncode == 0, cp_plan_b.stderr.strip())
        if cp_plan_b.returncode == 0:
            plan_b = parse_json_output(cp_plan_b.stdout)
            tr_b = plan_b.get("transitions", [])
            gates_b = [g for t in tr_b for g in t.get("corridor_gates", [])]
            check(
                "Step 5 Corridor B chain plans 3 steps with battery_carbon_handoff + fenced tradecomp",
                plan_b.get("step_count") == 3
                and plan_b.get("corridor_matches") == 1
                and "battery_carbon_handoff" in gates_b
                and len(tr_b) == 2
                and tr_b[1].get("handoff_kind") == "fenced_untrusted_data",
                str(plan_b),
            )

        cp_plan_c = run_tokn(
            tokn,
            [
                "chain",
                "plan",
                "--repo-root",
                str(repo),
                "--json",
                "/climsci assess heatwave extreme; then /geospatial map substation flood zone; "
                "then /powergrid run N-1 contingency",
            ],
            repo,
            env,
        )
        check("Step 7 chain plan climsci -> geospatial -> powergrid exits 0", cp_plan_c.returncode == 0, cp_plan_c.stderr.strip())
        if cp_plan_c.returncode == 0:
            plan_c = parse_json_output(cp_plan_c.stdout)
            tr_c = plan_c.get("transitions", [])
            gates_c = [g for t in tr_c for g in t.get("corridor_gates", [])]
            steps_c = plan_c.get("steps", [])
            check(
                "Step 7 challenge chain matches spatial_projection_handoff and maps /powergrid -> grideng",
                plan_c.get("step_count") == 3
                and plan_c.get("corridor_matches") == 1
                and "spatial_projection_handoff" in gates_c
                and len(steps_c) == 3
                and steps_c[2].get("domain") == "grideng",
                str(plan_c),
            )

        # Bonus: Ed25519 keygen + signed dossier seal/verify round-trip
        key_prefix = work / "audit"
        cp_kg = run_tokn(tokn, ["instrument", "keygen", "--out", str(key_prefix), "--json"], repo, env)
        check("Bonus keygen exits 0", cp_kg.returncode == 0, cp_kg.stderr.strip())
        signed_html = work / "corridor_a_signed.html"
        cp_ss = run_tokn(
            tokn,
            [
                "instrument",
                "seal",
                "--input",
                str(BUNDLES_DIR / "clinical_corridor.json"),
                "--out",
                str(signed_html),
                "--format",
                "html",
                "--sign-key",
                str(work / "audit.key"),
                "--title",
                "Clinical Oncology Corridor (Signed)",
                "--force",
                "--json",
            ],
            repo,
            env,
        )
        check("Bonus Ed25519 signed seal exits 0", cp_ss.returncode == 0, cp_ss.stderr.strip())
        cp_sv = run_tokn(
            tokn,
            ["instrument", "verify", str(signed_html), "--pubkey", str(work / "audit.pub"), "--json"],
            repo,
            env,
        )
        check("Bonus Ed25519 signed verify exits 0", cp_sv.returncode == 0, cp_sv.stderr.strip())
        if cp_sv.returncode == 0:
            svr = parse_json_output(cp_sv.stdout)
            check(
                "Bonus Ed25519 signature verified cleanly",
                svr.get("valid") is True
                and svr.get("integrity_kind") == "ed25519-signed"
                and svr.get("signature_checked") is True
                and svr.get("signature_valid") is True,
                str(svr),
            )

    for ok, name, detail in results:
        tag = "PASS" if ok else "FAIL"
        suffix = "" if ok or not detail else f"  [{detail}]"
        print(f"{tag}  {name}{suffix}")
    passed = sum(1 for ok, _, _ in results if ok)
    print(f"\n{passed}/{len(results)} checks passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
