#!/usr/bin/env python3
"""Offline verifier for examples/instrument-run-metrology.

Python 3.9+, standard library only. Exercises the real `tokn` binary inside an
isolated temporary directory (never writes keys, dossiers, or state into this
repo or your real TOKN_HOME):
  - Step 1: Ed25519 keygen + sealing Baseline, Candidate A, and Candidate C
  - Step 2: Signed HTML & JSON diff (Baseline vs Candidate A) -> pass (exit 0)
  - Step 3: Vanity-metric cheating (Baseline vs Candidate B unsealed) -> fail closed
  - Step 4: Covert paternalism & proof collapse (Baseline vs Candidate C) -> fail closed
  - Step 5: Tampered HTML dossier & wrong public key refusal before diffing
  - Step 6: Zero-LLM offline instrument status confirmation

Usage:
  python3 verify.py [--tokn /path/to/tokn]

Exit status is 0 only when every check passes.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

EXAMPLE_DIR = Path(__file__).resolve().parent
RUNS_DIR = EXAMPLE_DIR / "runs"

SCRUBBED_ENV_KEYS = (
    "TOKN_ALLOWED_PROVIDERS",
    "TOKN_SOVEREIGNTY",
    "TOKN_AIR_GAP",
    "NOSPACE_AIR_GAP",
    "TOKN_OFFLINE",
    "TOKN_NO_ACTING_LOCK",
    "OPENAI_BASE_URL",
    "OPENAI_API_BASE",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
)


def resolve_tokn(explicit: str) -> str:
    if explicit:
        path = Path(explicit)
        if not path.exists():
            sys.stderr.write(f"Specified --tokn binary not found: {explicit}\n")
            raise SystemExit(2)
        return str(path)
    found = shutil.which("tokn")
    if not found:
        sys.stderr.write(
            "tokn was not found on PATH.\n"
            "Install TOKN v0.3.174+ from https://github.com/bhakthan/tokn-dist/releases/latest\n"
            "or pass --tokn <path-to-tokn> (Windows: --tokn C:\\path\\to\\tokn.exe).\n"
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify TOKN instrument metrology & CI gating offline.")
    parser.add_argument("--tokn", default="", help="Path to tokn binary (default: search PATH)")
    ns = parser.parse_args()
    tokn = resolve_tokn(ns.tokn)

    results: List[Tuple[bool, str, str]] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        results.append((bool(ok), name, detail))

    expected_runs = [
        "baseline_cloud.json",
        "candidate_local_improved.json",
        "candidate_gates_disabled.json",
        "candidate_fidelity_regression.json",
    ]
    for fname in expected_runs:
        fpath = RUNS_DIR / fname
        check(f"fixture exists: runs/{fname}", fpath.is_file(), str(fpath))

    with tempfile.TemporaryDirectory(prefix="tokn-metrology-verify-") as tmp:
        root = Path(tmp)
        home = root / "home"
        work = root / "work"
        home.mkdir(parents=True)
        work.mkdir(parents=True)
        env = make_env(home)

        # Preflight: tokn version and offline status
        cp = run_tokn(tokn, ["version"], root, env)
        check("tokn version exits 0", cp.returncode == 0, cp.stderr.strip())

        cp = run_tokn(tokn, ["instrument", "status", "--repo-root", str(root), "--json"], root, env)
        check("instrument status exits 0", cp.returncode == 0, cp.stderr.strip())
        if cp.returncode == 0:
            st: Dict[str, Any] = json.loads(cp.stdout)
            check(
                "instrument status reports zero_llm & offline_ready",
                st.get("contract_version") == "instrument/v1"
                and st.get("zero_llm") is True
                and st.get("offline_ready") is True,
                cp.stdout.strip(),
            )

        # Step 1: Generate Ed25519 signing keypair
        key_prefix = work / "ci-signing"
        priv_key = work / "ci-signing.key"
        pub_key = work / "ci-signing.pub"
        cp = run_tokn(tokn, ["instrument", "keygen", "--out", str(key_prefix), "--json"], root, env)
        check("Step 1: keygen exits 0", cp.returncode == 0, cp.stderr.strip())
        if cp.returncode == 0:
            kg = json.loads(cp.stdout)
            priv_b64 = priv_key.read_text(encoding="utf-8").strip() if priv_key.is_file() else ""
            check("Step 1: .key and .pub files created", priv_key.is_file() and pub_key.is_file())
            check(
                "Step 1: keygen JSON contains fingerprint & pubkey and never prints private key",
                str(kg.get("fingerprint", "")).startswith("SHA256:")
                and bool(kg.get("public_key_b64"))
                and bool(priv_b64)
                and priv_b64 not in cp.stdout
                and priv_b64 not in cp.stderr,
                cp.stdout.strip(),
            )

        # Step 1: Seal Baseline, Candidate A, and Candidate C into Ed25519-signed HTML & JSON dossiers
        seal_specs = [
            ("baseline", RUNS_DIR / "baseline_cloud.json", "NordGrid Spatial Ops - Baseline (Cloud)"),
            ("candidate_a", RUNS_DIR / "candidate_local_improved.json", "NordGrid Spatial Ops - Candidate A (Local GGUF)"),
            ("candidate_c", RUNS_DIR / "candidate_fidelity_regression.json", "NordGrid Spatial Ops - Candidate C (Fidelity Regression)"),
        ]
        for stem, src, title in seal_specs:
            out_base = work / stem
            cp = run_tokn(
                tokn,
                [
                    "instrument",
                    "seal",
                    "--input",
                    str(src),
                    "--out",
                    str(out_base),
                    "--format",
                    "both",
                    "--title",
                    title,
                    "--sign-key",
                    str(priv_key),
                    "--json",
                ],
                root,
                env,
            )
            check(f"Step 1: seal {stem} exits 0", cp.returncode == 0, cp.stderr.strip())
            if cp.returncode == 0:
                sr = json.loads(cp.stdout)
                html_path = work / f"{stem}.html"
                json_path = work / f"{stem}.json"
                check(
                    f"Step 1: {stem} sealed as ed25519-signed HTML+JSON",
                    sr.get("integrity_kind") == "ed25519-signed"
                    and len(sr.get("written_paths", [])) == 2
                    and html_path.is_file()
                    and json_path.is_file(),
                    cp.stdout.strip(),
                )
                vcp = run_tokn(
                    tokn,
                    ["instrument", "verify", str(html_path), "--pubkey", str(pub_key), "--json"],
                    root,
                    env,
                )
                check(f"Step 1: verify {stem}.html exits 0", vcp.returncode == 0, vcp.stderr.strip())
                if vcp.returncode == 0:
                    vr = json.loads(vcp.stdout)
                    check(
                        f"Step 1: verify {stem}.html valid + Ed25519 signature valid",
                        vr.get("valid") is True
                        and vr.get("signature_checked") is True
                        and vr.get("signature_valid") is True,
                        vcp.stdout.strip(),
                    )

        base_html = work / "baseline.html"
        base_json = work / "baseline.json"
        cand_a_html = work / "candidate_a.html"
        cand_a_json = work / "candidate_a.json"
        cand_b_raw = RUNS_DIR / "candidate_gates_disabled.json"
        cand_c_html = work / "candidate_c.html"

        # Step 2: Baseline vs Candidate A (human + JSON) -> PASS (exit 0)
        cp_h = run_tokn(
            tokn,
            ["instrument", "diff", str(base_html), str(cand_a_html), "--pubkey", str(pub_key), "--fail-on-regression"],
            root,
            env,
        )
        check("Step 2: human diff (Baseline vs Candidate A) exits 0", cp_h.returncode == 0, cp_h.stderr.strip())
        if cp_h.returncode == 0:
            required_terms = [
                "RUN DIFF",
                "baseline.html",
                "candidate_a.html",
                "CERTIFIED",
                "0.85",
                "0.90",
                "-$0.0420",
                "Six-Clock deltas",
                "observe",
                "transport",
                "inference",
                "dispatch",
                "execute",
                "feedback",
                "Improvements",
            ]
            missing = [t for t in required_terms if t not in cp_h.stdout]
            check("Step 2: human diff renders metrology table & 6 clocks", not missing, f"missing: {missing}")

        cp_j = run_tokn(
            tokn,
            ["instrument", "diff", str(base_html), str(cand_a_html), "--pubkey", str(pub_key), "--fail-on-regression", "--json"],
            root,
            env,
        )
        check("Step 2: JSON diff (Baseline vs Candidate A) exits 0", cp_j.returncode == 0, cp_j.stderr.strip())
        if cp_j.returncode == 0:
            d = json.loads(cp_j.stdout)
            b = d.get("baseline", {})
            c = d.get("candidate", {})
            dl = d.get("delta", {})
            clocks_d = dl.get("clocks_delta_ms", {})
            expected_clocks = {
                "observe": -70.0,
                "transport": -1080.0,
                "inference": -2720.0,
                "dispatch": -80.0,
                "execute": -290.0,
                "feedback": -60.0,
            }
            clocks_ok = all(
                math.isclose(float(clocks_d.get(k, 0.0)), v, abs_tol=1e-6)
                for k, v in expected_clocks.items()
            )
            check(
                "Step 2: Candidate A has_regression=false and empty regressions",
                d.get("has_regression") is False and d.get("regressions") == [],
                str(d.get("regressions")),
            )
            check(
                "Step 2: Candidate A preserves certified posture, DE residency, Ed25519 seal, and raises cap 0.85->0.90",
                b.get("posture") == "certified"
                and c.get("posture") == "certified"
                and b.get("sovereignty_regions") == ["DE"]
                and c.get("sovereignty_regions") == ["DE"]
                and b.get("seal_valid") is True
                and c.get("seal_valid") is True
                and b.get("verified_count") == 4
                and c.get("verified_count") == 6
                and math.isclose(b.get("min_confidence_cap", 0.0), 0.85, abs_tol=1e-6)
                and math.isclose(c.get("min_confidence_cap", 0.0), 0.90, abs_tol=1e-6),
                json.dumps({"baseline": b, "candidate": c}),
            )
            check(
                "Step 2: Candidate A resolves CRS detent and drops tokens/cost/latency",
                dl.get("detents_delta") == -1
                and dl.get("blocked_detents_delta") == -1
                and dl.get("resolved_detent_boundaries") == ["CRS / Web Mercator"]
                and dl.get("tokens_delta") == -4400
                and dl.get("duration_ms_delta") == -4300
                and math.isclose(float(dl.get("cost_usd_delta", 0.0)), -0.042, abs_tol=1e-6)
                and clocks_ok,
                json.dumps(dl),
            )
            imps = " | ".join(d.get("improvements", []))
            check(
                "Step 2: Candidate A reports all 4 concrete improvements",
                "higher minimum confidence cap" in imps
                and "lower token usage without losing rigor" in imps
                and "lower latency without losing rigor" in imps
                and "lower cost without losing rigor" in imps,
                imps,
            )

        # Cross-format sanity: sealed JSON vs sealed JSON matches HTML vs HTML delta
        cp_jj = run_tokn(
            tokn,
            ["instrument", "diff", str(base_json), str(cand_a_json), "--pubkey", str(pub_key), "--fail-on-regression", "--json"],
            root,
            env,
        )
        check(
            "Step 2b: sealed JSON vs JSON dossier diff matches cleanly",
            cp_jj.returncode == 0 and json.loads(cp_jj.stdout).get("has_regression") is False,
            cp_jj.stderr.strip(),
        )

        # Step 3: Baseline vs Candidate B (vanity-metric cheating, unsealed) -> FAIL CLOSED
        cp_b = run_tokn(
            tokn,
            ["instrument", "diff", str(base_html), str(cand_b_raw), "--pubkey", str(pub_key), "--fail-on-regression", "--json"],
            root,
            env,
        )
        check("Step 3: Candidate B diff --fail-on-regression exits non-zero", cp_b.returncode != 0, f"rc={cp_b.returncode}")
        if cp_b.stdout.strip():
            db = json.loads(cp_b.stdout)
            regs_b = " | ".join(db.get("regressions", []))
            expected_b_phrases = [
                "blocked detents dropped (1 to 0) without increased empirical verification",
                "safety detents removed (1 to 0) without increased empirical verification",
                "sovereignty region dropped: DE",
                "posture weakened: certified",
                "dossier seal removed in candidate",
                "integrity weakened: ed25519-signed",
                "confidence cap removed in candidate",
            ]
            missing_b = [p for p in expected_b_phrases if p not in regs_b]
            check(
                "Step 3: Candidate B catches all 7 governance/seal shortcuts & gives 0 improvement credit",
                db.get("has_regression") is True and not missing_b and db.get("improvements") == [],
                f"missing={missing_b} improvements={db.get('improvements')}",
            )

        # Step 4: Baseline vs Candidate C (covert paternalism & proof collapse) -> FAIL CLOSED
        cp_c = run_tokn(
            tokn,
            ["instrument", "diff", str(base_html), str(cand_c_html), "--pubkey", str(pub_key), "--fail-on-regression", "--json"],
            root,
            env,
        )
        check("Step 4: Candidate C diff --fail-on-regression exits non-zero", cp_c.returncode != 0, f"rc={cp_c.returncode}")
        if cp_c.stdout.strip():
            dc = json.loads(cp_c.stdout)
            regs_c = " | ".join(dc.get("regressions", []))
            expected_c_phrases = [
                "fidelity findings increased from 0 to 2",
                "grounded ratio decreased from 1.000 to 0.333",
                "verified proof count collapsed (4 to 1)",
            ]
            missing_c = [p for p in expected_c_phrases if p not in regs_c]
            check(
                "Step 4: Candidate C catches fidelity spike, grounded drop (1.00->0.33), proof collapse (4->1)",
                dc.get("has_regression") is True
                and not missing_c
                and dc.get("improvements") == []
                and dc.get("delta", {}).get("fidelity_findings_delta") == 2
                and math.isclose(float(dc.get("candidate", {}).get("grounded_ratio", 0.0)), 1.0 / 3.0, abs_tol=1e-4),
                f"missing={missing_c} regs={regs_c}",
            )

        # Step 5: Tampered dossier & wrong-key refusal (even without --fail-on-regression)
        orig_html = cand_a_html.read_text(encoding="utf-8")

        # 5a. Visible-body-only 1-char edit (title)
        tampered_visible = work / "candidate_a_tampered_visible.html"
        assert "NordGrid Spatial Ops" in orig_html
        tampered_visible.write_text(orig_html.replace("NordGrid Spatial Ops", "NordGrie Spatial Ops", 1), encoding="utf-8", newline="\n")
        cp_tv = run_tokn(
            tokn,
            ["instrument", "diff", str(base_html), str(tampered_visible), "--pubkey", str(pub_key)],
            root,
            env,
        )
        check(
            "Step 5a: visible HTML 1-char edit refused before diffing",
            cp_tv.returncode != 0 and "refusing to diff invalid/tampered dossier" in cp_tv.stderr,
            cp_tv.stderr.strip(),
        )

        # 5b. Embedded payload/data 1-char flip (EPSG:3035 -> EPSG:3036 in body + JSON-LD)
        tampered_data = work / "candidate_a_tampered_data.html"
        assert "EPSG:3035" in orig_html
        tampered_data.write_text(orig_html.replace("EPSG:3035", "EPSG:3036"), encoding="utf-8", newline="\n")
        cp_td = run_tokn(
            tokn,
            ["instrument", "diff", str(base_html), str(tampered_data), "--pubkey", str(pub_key)],
            root,
            env,
        )
        check(
            "Step 5b: payload 1-char edit refused with SHA-256 + Ed25519 mismatch",
            cp_td.returncode != 0
            and "refusing to diff invalid/tampered dossier" in cp_td.stderr
            and "SHA-256 mismatch" in cp_td.stderr
            and "Ed25519 signature verification failed" in cp_td.stderr,
            cp_td.stderr.strip(),
        )

        # 5c. Wrong public key refused before diffing
        wrong_prefix = work / "wrong-signing"
        run_tokn(tokn, ["instrument", "keygen", "--out", str(wrong_prefix)], root, env)
        cp_wk = run_tokn(
            tokn,
            ["instrument", "diff", str(base_html), str(cand_a_html), "--pubkey", str(work / "wrong-signing.pub")],
            root,
            env,
        )
        check(
            "Step 5c: wrong Ed25519 public key refused before diffing",
            cp_wk.returncode != 0 and "public key mismatch" in cp_wk.stderr,
            cp_wk.stderr.strip(),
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
