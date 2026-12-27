#!/usr/bin/env python3
"""End-to-end offline verifier for TOKN Calibrated Dossiers & Air-Gap Verification.

Runs strictly with the Python standard library against an installed TOKN binary
(v0.3.174+). Creates an isolated scratch directory, executes Steps 1-6:
  - Step 1: Validate synthetic Meridian Genomics Case #408 EnvelopeBundle
  - Step 2: Seal SHA-256 tamper-evident dossier (light, both) & verify offline;
            confirm honest SHA-256 notice, certified-posture warning, and PHI redaction
  - Step 3: Generate offline Ed25519 keypair via `tokn instrument keygen` and assert
            private key material never leaks to stdout/stderr
  - Step 4: Upgrade / re-sign SHA-256 dossier to dark Ed25519-signed dossier and
            verify stale unsigned warning clears while preserving turns, detents,
            taints, sovereignty, and corridor handoff
  - Step 5: Verify signed HTML & JSON dossiers against trusted pubkey and assert
            zero external network asset/resource URLs in rendered HTML
  - Step 6: Adversarial tamper & forgery suite (all 5 checks fail closed):
      1. Visible HTML tampering (`VUS` -> `PATHOGENIC`) with intact JSON-LD script
      2. Case-variant JSON key injection (`"TITLE": "PATHOGENIC"`)
      3. `.html` polyglot disguise (`{"x":"<h1>PATHOGENIC</h1>"}` named `.html`)
      4. Wrong Ed25519 public key + empty `--pubkey ""`
      5. Overwrite protection without `--force` (refuses) and with `--force` (succeeds)
Removes the scratch directory cleanly on exit.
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

HERE = Path(__file__).resolve().parent
BUNDLE = HERE / "envelopes" / "meridian_case.json"
SCRIPT_MARKER = '<script type="application/ld+json" id="tokn-dossier-ir">'


def run_tokn(
    tokn: str,
    args: list[str],
    cwd: Path,
    expect_ok: bool = True,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["TOKN_NO_REGISTER"] = "1"
    env["TOKN_NO_UPDATE_CHECK"] = "1"
    proc = subprocess.run(
        [tokn, *args],
        cwd=str(cwd),
        env=env,
        text=True,
        encoding="utf-8",
        errors="replace",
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
    parser = argparse.ArgumentParser(
        description="Verify TOKN Calibrated Dossiers & Air-Gap Verification walkthrough"
    )
    parser.add_argument("--tokn", default=shutil.which("tokn") or "tokn", help="Path to tokn binary")
    parser.add_argument("--keep-work", action="store_true", help="Keep scratch work directory after exit")
    ns = parser.parse_args()

    work = Path(tempfile.mkdtemp(prefix="tokn-dossier-verify-"))
    try:
        # Step 0: Preflight binary check
        ver = run_tokn(ns.tokn, ["version"], cwd=work)
        print(f"[0/6] binary OK: {ver.stdout.splitlines()[0].strip()}")

        # Step 1: Validate synthetic EnvelopeBundle
        bundle = json.loads(BUNDLE.read_text(encoding="utf-8"))
        assert bundle["contract_version"] == "instrument/v1", bundle
        assert bundle["domain"] == "precmed" and bundle["posture"] == "certified", bundle
        assert len(bundle["envelopes"]) == 2, bundle
        assert bundle["corridor"]["handoffs"][0]["from_domain"] == "genomics", bundle
        print(
            f"[1/6] EnvelopeBundle loaded: {len(bundle['envelopes'])} turns, "
            f"domain={bundle['domain']}, posture={bundle['posture']}, taints={bundle['corridor']['taints']}"
        )

        # Step 2: Seal SHA-256 tamper-evident dossier (light, both) & verify offline
        sha_base = work / "meridian"
        p_seal = run_tokn(
            ns.tokn,
            [
                "instrument",
                "seal",
                "--input",
                str(BUNDLE),
                "--out",
                str(sha_base),
                "--format",
                "both",
                "--theme",
                "light",
                "--title",
                "Meridian Genomics Case #408",
                "--json",
            ],
            cwd=work,
        )
        seal_rep = parse_json_stdout(p_seal, "sha256-seal")
        assert seal_rep["integrity_kind"] == "sha256-tamper-evident", seal_rep
        assert abs(seal_rep["grounded_ratio"] - 0.8) < 1e-9, seal_rep
        assert "NOT a cryptographic signature" in seal_rep["notice"], seal_rep
        assert "no Ed25519 signing key provided" in seal_rep["notice"], seal_rep

        sha_html = work / "meridian.html"
        sha_json = work / "meridian.json"
        assert sha_html.is_file() and sha_json.is_file()

        p_v_html = run_tokn(ns.tokn, ["instrument", "verify", str(sha_html), "--json"], cwd=work)
        v_html = parse_json_stdout(p_v_html, "verify-sha-html")
        assert v_html["valid"] is True and v_html["integrity_kind"] == "sha256-tamper-evident", v_html
        assert v_html["signature_checked"] is False, v_html

        p_v_json = run_tokn(ns.tokn, ["instrument", "verify", str(sha_json), "--json"], cwd=work)
        v_json = parse_json_stdout(p_v_json, "verify-sha-json")
        assert v_json["valid"] is True and v_json["turn_count"] == 2 and v_json["detent_count"] == 1, v_json
        dos_unsigned = v_json["dossier"]
        assert dos_unsigned["honesty"]["redacted_fields"] is True, dos_unsigned["honesty"]
        detent = dos_unsigned["turns"][1]["detents"][0]
        assert detent["redacted"] is True and "withheld" in detent["reading"], detent
        assert any("no Ed25519 signing key provided" in w for w in dos_unsigned["honesty"]["warnings"]), dos_unsigned["honesty"]
        print(
            f"[2/6] SHA-256 dossier sealed & verified: {seal_rep['dossier_id']} "
            f"(grounded={seal_rep['grounded_ratio']*100:.0f}%, PHI redacted=True, unsigned certified warning present)"
        )

        # Step 3: Offline Ed25519 keygen
        key_prefix = work / "board-signing"
        p_kg = run_tokn(ns.tokn, ["instrument", "keygen", "--out", str(key_prefix), "--json"], cwd=work)
        kg = parse_json_stdout(p_kg, "keygen")
        priv_path = Path(kg["private_key_path"])
        pub_path = Path(kg["public_key_path"])
        assert priv_path.is_file() and pub_path.is_file(), kg
        assert kg["fingerprint"].startswith("SHA256:"), kg
        priv_text = priv_path.read_text(encoding="utf-8").strip()
        assert priv_text and priv_text not in p_kg.stdout and priv_text not in p_kg.stderr, "private key leaked"
        assert kg["public_key_b64"] == pub_path.read_text(encoding="utf-8").strip(), kg
        print(f"[3/6] Offline Ed25519 keygen OK: {kg['fingerprint']} (private key withheld from stdout/stderr)")

        # Step 4: Re-sign / upgrade existing SHA-256 dossier -> Ed25519-signed dark dossier
        signed_base = work / "meridian-signed"
        p_resign = run_tokn(
            ns.tokn,
            [
                "instrument",
                "seal",
                "--input",
                str(sha_json),
                "--sign-key",
                str(priv_path),
                "--format",
                "both",
                "--theme",
                "dark",
                "--out",
                str(signed_base),
                "--json",
            ],
            cwd=work,
        )
        resign = parse_json_stdout(p_resign, "resign")
        assert resign["integrity_kind"] == "ed25519-signed", resign
        assert resign["dossier_id"] != seal_rep["dossier_id"], resign
        assert priv_text not in p_resign.stdout and priv_text not in p_resign.stderr, "private key leaked during seal"

        signed_html = work / "meridian-signed.html"
        signed_json = work / "meridian-signed.json"
        assert signed_html.is_file() and signed_json.is_file()
        print(f"[4/6] Upgraded to Ed25519 dark dossier: {resign['dossier_id']}")

        # Step 5: Verify offline against trusted pubkey + confirm zero external asset URLs
        for label, target in [("html", signed_html), ("json", signed_json)]:
            p_ver = run_tokn(
                ns.tokn,
                ["instrument", "verify", str(target), "--pubkey", str(pub_path), "--json"],
                cwd=work,
            )
            vr = parse_json_stdout(p_ver, f"verify-signed-{label}")
            assert vr["valid"] is True and vr["integrity_kind"] == "ed25519-signed", vr
            assert vr["signature_checked"] is True and vr["signature_valid"] is True, vr
            d = vr["dossier"]
            assert d["theme"] == "dark" and d["posture"] == "certified", d
            assert d["honesty"]["warnings"] == [], f"stale warning kept: {d['honesty']['warnings']}"
            assert d["turns"] == dos_unsigned["turns"], "turns mutated across re-sign"
            assert d["corridor"] == dos_unsigned["corridor"], "corridor mutated across re-sign"

        # Also verify raw base64 pubkey form and human text output
        p_txt = run_tokn(
            ns.tokn,
            ["instrument", "verify", str(signed_html), "--pubkey", kg["public_key_b64"]],
            cwd=work,
        )
        assert "Verdict:        VALID" in p_txt.stdout and "Signature:      true" in p_txt.stdout, p_txt.stdout

        html_text = signed_html.read_text(encoding="utf-8")
        assert 'data-theme="dark"' in html_text, "missing dark theme attribute"
        assert "Corridor Handoff History" in html_text, "missing Corridor Handoff History"
        assert "Privacy / Redaction Disclosure" in html_text, "missing Privacy / Redaction Disclosure"
        assert "Honesty Ledger" in html_text, "missing Honesty Ledger"
        for pat in (
            r'(?i)<link\b[^>]*\bhref\s*=\s*["\']?https?://',
            r'(?i)<script\b[^>]*\bsrc\s*=\s*["\']?https?://',
            r'(?i)<img\b[^>]*\bsrc\s*=\s*["\']?https?://',
            r'(?i)url\(\s*["\']?https?://',
        ):
            assert not re.search(pat, html_text), f"external asset dependency found: {pat}"
        urls = set(re.findall(r'https?://[^\s"\'<>]+', html_text))
        assert urls == {"https://tokn.dev/ns/instrument/v1"}, f"unexpected URLs in HTML: {urls}"
        print("[5/6] Ed25519 signature verified (HTML + JSON); zero external asset URLs confirmed")

        # Step 6: Adversarial tamper & forgery suite (all 5 must fail closed)
        # 6.1 Visible HTML tampering (`VUS` -> `PATHOGENIC`) leaving <script id="tokn-dossier-ir"> intact
        head, marker, tail = html_text.partition(SCRIPT_MARKER)
        assert marker == SCRIPT_MARKER and "VUS" in head
        attack1 = work / "attack1-visible.html"
        attack1.write_text(head.replace("VUS", "PATHOGENIC", 1) + marker + tail, encoding="utf-8")
        p_a1 = run_tokn(
            ns.tokn,
            ["instrument", "verify", str(attack1), "--pubkey", str(pub_path), "--json"],
            cwd=work,
            expect_ok=False,
        )
        r_a1 = parse_json_stdout(p_a1, "attack1")
        assert r_a1["valid"] is False and r_a1["signature_valid"] is True, r_a1
        assert any("rendered HTML differs" in e for e in r_a1["errors"]), r_a1

        # 6.2 Case-variant JSON key injection (`"TITLE": "PATHOGENIC"`)
        json_text = signed_json.read_text(encoding="utf-8")
        assert '"title":' in json_text
        attack2 = work / "attack2-casekey.json"
        attack2.write_text(
            json_text.replace('"title":', '"TITLE": "PATHOGENIC",\n  "title":', 1),
            encoding="utf-8",
        )
        p_a2 = run_tokn(
            ns.tokn,
            ["instrument", "verify", str(attack2), "--pubkey", str(pub_path), "--json"],
            cwd=work,
            expect_ok=False,
        )
        r_a2 = parse_json_stdout(p_a2, "attack2")
        assert r_a2["valid"] is False and any("case-variant JSON key" in e for e in r_a2["errors"]), r_a2

        # 6.3 Polyglot `.html` carrying JSON object
        attack3 = work / "attack3-polyglot.html"
        attack3.write_text('{"x":"<h1>PATHOGENIC</h1>"}', encoding="utf-8")
        p_a3 = run_tokn(
            ns.tokn,
            ["instrument", "verify", str(attack3), "--pubkey", str(pub_path), "--json"],
            cwd=work,
            expect_ok=False,
        )
        r_a3 = parse_json_stdout(p_a3, "attack3")
        assert r_a3["valid"] is False and any("tokn-dossier-ir was not found" in e for e in r_a3["errors"]), r_a3

        # 6.4 Wrong Ed25519 public key AND empty `--pubkey ""`
        rogue_prefix = work / "rogue"
        run_tokn(ns.tokn, ["instrument", "keygen", "--out", str(rogue_prefix), "--json"], cwd=work)
        p_a4a = run_tokn(
            ns.tokn,
            ["instrument", "verify", str(signed_html), "--pubkey", str(work / "rogue.pub"), "--json"],
            cwd=work,
            expect_ok=False,
        )
        r_a4a = parse_json_stdout(p_a4a, "attack4a")
        assert r_a4a["valid"] is False and r_a4a["signature_valid"] is False, r_a4a
        assert any("public key mismatch" in e for e in r_a4a["errors"]), r_a4a

        p_a4b = run_tokn(
            ns.tokn,
            ["instrument", "verify", str(signed_html), "--pubkey", "", "--json"],
            cwd=work,
            expect_ok=False,
        )
        assert "refusing to skip signature verification" in (p_a4b.stderr + p_a4b.stdout), p_a4b

        # 6.5 Overwrite protection without `--force` vs with `--force`
        before_bytes = signed_html.read_bytes()
        p_a5a = run_tokn(
            ns.tokn,
            ["instrument", "seal", "--input", str(BUNDLE), "--out", str(signed_html), "--json"],
            cwd=work,
            expect_ok=False,
        )
        assert "pass --force to overwrite" in (p_a5a.stderr + p_a5a.stdout), p_a5a
        assert signed_html.read_bytes() == before_bytes, "file was modified without --force"

        p_a5b = run_tokn(
            ns.tokn,
            ["instrument", "seal", "--input", str(BUNDLE), "--out", str(signed_html), "--force", "--json"],
            cwd=work,
        )
        assert parse_json_stdout(p_a5b, "attack5b")["written_paths"] == [str(signed_html)]
        print("[6/6] All 5 adversarial tamper/forgery checks & overwrite protection passed fail-closed")
        print("\nALL CHECKS PASSED.")
        return 0
    finally:
        if ns.keep_work:
            print(f"Kept scratch directory: {work}", file=sys.stderr)
        else:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
