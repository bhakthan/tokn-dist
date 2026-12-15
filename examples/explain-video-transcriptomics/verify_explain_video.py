#!/usr/bin/env python3
"""Live end-to-end verifier for TOKN /explain-video (v0.3.159+).

Runs TOKN's Code-First Solution Explainer Video Studio live across:
  - Tier 0 (cinema-html): standalone 60fps HTML5 Canvas + lossless receipt inspector
  - Tier 1 (python-ffmpeg): pure-stdlib Python 5x7 font keyframes + FFmpeg MP4
  - Tier 2 (cpp-engine): generated C++20 engine + synced WAV + ESM captions.cjs + MP4
  - Tier 3 (astra prompt): receipt-pinned director prompts for gpt-6.3-astra
  - Fail-closed guarantees: native DE adapter, showcase labeling, PHI refusal,
    SHA-256 tamper rejection, semantic storyboard tamper rejection, and
    cross-domain powergrid generality.

Usage:
  python verify_explain_video.py
  python verify_explain_video.py --keep-out work/alderbrook_bundle
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent


def find_tokn() -> str:
    env_bin = os.environ.get("TOKN_BIN", "").strip()
    if env_bin and Path(env_bin).is_file():
        return env_bin
    for name in ("tokn.exe", "tokn"):
        found = shutil.which(name)
        if found:
            return found
    raise SystemExit(
        "ERROR: TOKN binary not found on PATH (and TOKN_BIN is unset).\n"
        "Download the latest binary from https://github.com/bhakthan/tokn-dist/releases/latest\n"
        "or set TOKN_BIN=/path/to/tokn and re-run."
    )


def run_tokn(tokn_bin: str, args: List[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["TOKN_NO_REGISTER"] = "1"
    env["TOKN_NO_UPDATE_CHECK"] = "1"
    return subprocess.run(
        [tokn_bin, *args],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def parse_json_stdout(proc: subprocess.CompletedProcess[str], label: str) -> Dict[str, Any]:
    raw = (proc.stdout or "").strip()
    start = raw.find("{")
    if start < 0:
        raise AssertionError(f"{label}: expected JSON on stdout, got:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
    return json.loads(raw[start:])


def distinct_ppm_colors(ppm_path: Path, sample_limit: int = 8) -> int:
    data = ppm_path.read_bytes()
    nl = 0
    hdr_end = 0
    for i, b in enumerate(data):
        if b == 10:
            nl += 1
            if nl == 3:
                hdr_end = i + 1
                break
    seen = set()
    for i in range(hdr_end, len(data) - 2, 3):
        seen.add((data[i], data[i + 1], data[i + 2]))
        if len(seen) >= sample_limit:
            break
    return len(seen)


class Checker:
    def __init__(self) -> None:
        self.passed = 0
        self.failed = 0

    def check(self, cond: bool, name: str, detail: str = "") -> None:
        if cond:
            self.passed += 1
            suffix = f" ({detail})" if detail else ""
            print(f"  [PASS] {name}{suffix}")
        else:
            self.failed += 1
            print(f"  [FAIL] {name}: {detail}", file=sys.stderr)


def main() -> int:
    ap = argparse.ArgumentParser(description="Live verifier for TOKN /explain-video transcriptomics showcase")
    ap.add_argument("--keep-out", default="", help="Optional directory to keep the rendered Alderbrook bundle for inspection")
    args = ap.parse_args()

    tokn_bin = find_tokn()
    c = Checker()
    print(f"Using TOKN binary: {tokn_bin}")

    # 1. Doctor & frontier model detection.
    proc = run_tokn(tokn_bin, ["explain-video", "doctor", "--model", "gpt-6.3-astra", "--json"], ROOT)
    c.check(proc.returncode == 0, "doctor_exit_zero", f"rc={proc.returncode}")
    doc = parse_json_stdout(proc, "doctor")
    c.check(doc.get("cinema_html_ready") is True, "doctor_tier0_cinema_ready")
    c.check(doc.get("frontier_code_video") is True, "doctor_detects_gpt63_astra")
    has_python = bool(doc.get("resolved_python"))
    has_ffmpeg = bool(doc.get("resolved_ffmpeg"))
    has_cpp = bool(doc.get("resolved_cpp"))
    has_node = bool(doc.get("resolved_node"))
    print(f"  Toolchain detected: python={has_python} ffmpeg={has_ffmpeg} cpp={has_cpp} node={has_node}")

    # 2. Plan against verified Alderbrook BioLabs RNA-seq receipt.
    alderbrook_rel = "fixtures/alderbrook_rnaseq_receipt.json"
    proc = run_tokn(
        tokn_bin,
        ["explain-video", "plan", "--domain", "transcriptomics", "--receipts", alderbrook_rel, "--repo-root", str(ROOT), "--json"],
        ROOT,
    )
    c.check(proc.returncode == 0, "plan_alderbrook_exit_zero", f"rc={proc.returncode}")
    plan = parse_json_stdout(proc, "plan")
    c.check(plan.get("mode") == "verified_receipt", "plan_mode_verified_receipt", str(plan.get("mode")))
    c.check(len(plan.get("scenes") or []) == 6, "plan_scene_count_6", str(len(plan.get("scenes") or [])))
    rec_meta = plan.get("receipt") or {}
    c.check(rec_meta.get("sample_count") == 7, "plan_sample_count_7", str(rec_meta.get("sample_count")))
    c.check(rec_meta.get("gene_count") == 18420, "plan_gene_count_18420", str(rec_meta.get("gene_count")))
    c.check(rec_meta.get("gate_count") == 8, "plan_corridor_count_8", str(rec_meta.get("gate_count")))
    c.check(len(str(rec_meta.get("receipt_sha256") or "")) == 64, "plan_sha256_64_hex")

    with tempfile.TemporaryDirectory(prefix="tokn-xvid-verify-") as tmp_str:
        tmp = Path(tmp_str)
        bundle_dir = Path(args.keep_out).resolve() if args.keep_out else (tmp / "alderbrook_bundle")
        bundle_dir.parent.mkdir(parents=True, exist_ok=True)

        # 3. Generate full polyglot bundle + execute live local render.
        proc = run_tokn(
            tokn_bin,
            [
                "explain-video", "generate",
                "--domain", "transcriptomics",
                "--receipts", alderbrook_rel,
                "--repo-root", str(ROOT),
                "--backend", "all",
                "--model", "gpt-6.3-astra",
                "--title", "Alderbrook BioLabs — A549 IFN-gamma RNA-Seq Explainer",
                "--out", str(bundle_dir),
                "--render",
                "--json",
            ],
            ROOT,
        )
        c.check(proc.returncode == 0, "generate_alderbrook_exit_zero", f"rc={proc.returncode}" if proc.returncode == 0 else proc.stderr.strip()[:200])
        gen = parse_json_stdout(proc, "generate")
        c.check(gen.get("mode") == "verified_receipt", "generate_mode_verified_receipt")
        c.check((gen.get("verification") or {}).get("passed") is True, "generate_embedded_verify_pass")

        expected_files = [
            "receipts.json",
            "storyboard.json",
            "manifest.json",
            "cinema.html",
            "astra_director_prompt.md",
            "astra_3d_blender_prompt.md",
            "python/render_explainer.py",
            "cpp/scene_data.hpp",
            "cpp/engine.hpp",
            "cpp/main.cpp",
            "cpp/narration.py",
            "cpp/captions.cjs",
            "cpp/build.sh",
            "cpp/build.ps1",
        ]
        missing = [rel for rel in expected_files if not (bundle_dir / rel).is_file()]
        c.check(len(missing) == 0, "all_14_polyglot_files_present", f"missing={missing}")

        crlf_files = [rel for rel in expected_files if b"\r\n" in (bundle_dir / rel).read_bytes()]
        c.check(len(crlf_files) == 0, "all_generated_files_lf_normalized", f"crlf={crlf_files}")

        # Verify receipt SHA-256 independently + lossless >53-bit integer preservation.
        rec_bytes = (bundle_dir / "receipts.json").read_bytes()
        sha_actual = hashlib.sha256(rec_bytes).hexdigest()
        c.check(sha_actual == gen.get("receipt_sha256"), "independent_sha256_matches_manifest", sha_actual[:12])
        html_text = (bundle_dir / "cinema.html").read_text(encoding="utf-8")
        c.check("9007199254740993" in rec_bytes.decode("utf-8"), "lossless_64bit_int_in_receipts_json")
        c.check("9007199254740993" in html_text, "lossless_64bit_int_in_cinema_html")
        c.check("VERIFIED RECEIPT" in html_text and "SYNTHETIC DEMO" not in html_text, "cinema_html_verified_badge_only")
        c.check(sha_actual[:12] in html_text, "cinema_html_binds_receipt_sha256")

        # Verify Tier-1 Python keyframes & MP4 when installed (v0.3.160 emits >=6 keyframes including FocusCue segments).
        if has_python:
            kf_dir = bundle_dir / "out" / "keyframes"
            kf_files = sorted(kf_dir.glob("scene_*.ppm")) if kf_dir.is_dir() else []
            c.check(len(kf_files) >= 6, "tier1_python_keyframes_rendered", f"found={len(kf_files)}")
            if kf_files:
                colors = distinct_ppm_colors(kf_files[0])
                c.check(colors >= 5, "tier1_python_keyframe_nonblank_rich_rgb", f"distinct_colors>={colors}")
        if has_python and has_ffmpeg:
            mp4 = bundle_dir / "out" / "explainer.mp4"
            c.check(mp4.is_file() and mp4.stat().st_size > 10_000, "tier1_explainer_mp4_encoded", f"bytes={mp4.stat().st_size if mp4.is_file() else 0}")
            c.check(gen.get("video_encoded") is True, "manifest_reports_video_encoded_true")
        if has_node:
            vtt = bundle_dir / "cpp" / "captions.vtt"
            srt = bundle_dir / "cpp" / "captions.srt"
            c.check(vtt.is_file() and "WEBVTT" in vtt.read_text(encoding="utf-8"), "tier2_node_captions_vtt_written")
            c.check(srt.is_file() and "-->" in srt.read_text(encoding="utf-8"), "tier2_node_captions_srt_written")

        # 4. Run standalone `tokn explain-video verify` on the clean bundle.
        proc = run_tokn(tokn_bin, ["explain-video", "verify", str(bundle_dir), "--json"], ROOT)
        c.check(proc.returncode == 0, "verify_clean_bundle_exit_zero")
        ver = parse_json_stdout(proc, "verify_clean")
        c.check(
            ver.get("passed") is True
            and ver.get("receipt_sha256_valid") is True
            and ver.get("semantic_consistent") is True
            and ver.get("phi_clean") is True
            and ver.get("timeline_valid") is True
            and ver.get("domain_framing_valid") is True,
            "verify_all_5_gates_pass",
        )

        # 5. Live Tier-2 C++20 build & render check (when C++20 compiler + Python exist).
        if has_cpp and has_python:
            if platform.system() == "Windows":
                shell_bin = shutil.which("pwsh") or shutil.which("powershell")
                build_cmd = [shell_bin, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(bundle_dir / "cpp" / "build.ps1")]
            else:
                build_cmd = ["bash", str(bundle_dir / "cpp" / "build.sh")]
            bproc = subprocess.run(build_cmd, cwd=str(bundle_dir), capture_output=True, text=True, encoding="utf-8", errors="replace")
            c.check(bproc.returncode == 0, "tier2_cpp20_build_script_exit_zero", (bproc.stderr or bproc.stdout)[-240:].strip())
            cpp_kf = bundle_dir / "out" / "keyframes" / "cpp_scene_06.ppm"
            c.check(cpp_kf.is_file(), "tier2_cpp20_scene06_keyframe_written")
            if has_ffmpeg:
                cpp_mp4 = bundle_dir / "out" / "explainer_cpp.mp4"
                c.check(
                    cpp_mp4.is_file() and cpp_mp4.stat().st_size > 10_000,
                    "tier2_cpp20_explainer_cpp_mp4_encoded",
                    f"bytes={cpp_mp4.stat().st_size if cpp_mp4.is_file() else 0}",
                )

        # 6. Tier-3 Astra 3D director prompt check.
        proc = run_tokn(
            tokn_bin,
            [
                "explain-video", "prompt",
                "--domain", "transcriptomics",
                "--receipts", alderbrook_rel,
                "--repo-root", str(ROOT),
                "--target", "blender",
                "--model", "gpt-6.3-astra",
                "--json",
            ],
            ROOT,
        )
        c.check(proc.returncode == 0, "tier3_astra_prompt_json_exit_zero")
        pjson = parse_json_stdout(proc, "prompt")
        c.check(pjson.get("receipt_sha256") == sha_actual and "gpt-6.3-astra" in str(pjson.get("prompt")), "tier3_astra_prompt_pinned_to_sha256")

        # 7. Native run_differential_expression receipt adapter (no fabricated scenes!).
        native_out = tmp / "native_de_bundle"
        proc = run_tokn(
            tokn_bin,
            [
                "explain-video", "generate",
                "--domain", "transcriptomics",
                "--receipts", "fixtures/native_de_receipt.json",
                "--repo-root", str(ROOT),
                "--backend", "cinema-html",
                "--out", str(native_out),
                "--json",
            ],
            ROOT,
        )
        c.check(proc.returncode == 0, "native_de_adapter_exit_zero", f"rc={proc.returncode}" if proc.returncode == 0 else proc.stderr.strip()[:200])
        ngen = parse_json_stdout(proc, "native_de")
        c.check(ngen.get("mode") == "verified_receipt" and ngen.get("scene_count") == 3, "native_de_omits_unsupported_scenes", f"scenes={ngen.get('scene_count')}")
        nsb = json.loads((native_out / "storyboard.json").read_text(encoding="utf-8"))
        c.check((nsb.get("receipt") or {}).get("gene_count") == 12000, "native_de_preserves_genes_tested_12000")
        volcano_scenes = [s for s in nsb.get("scenes", []) if s.get("visual") == "volcano_plot"]
        c.check(len(volcano_scenes) == 1 and "BONFERRONI" in str(volcano_scenes[0].get("badge", "")).upper(), "native_de_preserves_bonferroni_fwer_p")

        # 8. Showcase demo mode explicitly discloses SYNTHETIC DEMO.
        demo_out = tmp / "showcase_demo_bundle"
        proc = run_tokn(
            tokn_bin,
            ["explain-video", "generate", "--domain", "transcriptomics", "--backend", "cinema-html", "--out", str(demo_out), "--json"],
            ROOT,
        )
        c.check(proc.returncode == 0, "showcase_demo_exit_zero")
        dgen = parse_json_stdout(proc, "demo")
        c.check(dgen.get("mode") == "showcase_demo", "showcase_demo_mode_explicit")
        c.check("SYNTHETIC DEMO" in (demo_out / "cinema.html").read_text(encoding="utf-8"), "showcase_demo_banner_disclosed")

        # 9. Fail-closed PHI refusal before writing any frame.
        phi_out = tmp / "phi_blocked"
        proc = run_tokn(
            tokn_bin,
            [
                "explain-video", "generate",
                "--domain", "transcriptomics",
                "--receipts", "fixtures/phi_leak_receipt.json",
                "--repo-root", str(ROOT),
                "--backend", "cinema-html",
                "--out", str(phi_out),
            ],
            ROOT,
        )
        combined_err = (proc.stdout + "\n" + proc.stderr).lower()
        c.check(proc.returncode != 0 and ("patient_id" in combined_err or "ssn" in combined_err), "phi_leak_refused_fail_closed")
        c.check(not phi_out.exists(), "phi_refusal_writes_zero_artifacts")

        # 10. Closed-loop tamper detection on a disposable copy:
        #     (a) Semantic storyboard tamper (mutating counts/duration without changing receipts.json)
        tamper_dir = tmp / "tamper_copy"
        shutil.copytree(bundle_dir, tamper_dir)
        sb_path = tamper_dir / "storyboard.json"
        sb_orig = sb_path.read_text(encoding="utf-8")
        sb_mut = json.loads(sb_orig)
        sb_mut["receipt"]["sample_count"] = 999
        sb_mut["total_duration_sec"] = 999.0
        sb_path.write_text(json.dumps(sb_mut, indent=2), encoding="utf-8")
        proc = run_tokn(tokn_bin, ["explain-video", "verify", str(tamper_dir), "--json"], ROOT)
        sem_ver = parse_json_stdout(proc, "tamper_semantic")
        c.check(
            proc.returncode != 0 and sem_ver.get("passed") is False and sem_ver.get("semantic_consistent") is False,
            "verify_catches_semantic_storyboard_tamper",
        )
        sb_path.write_text(sb_orig, encoding="utf-8")

        #     (b) Receipt SHA-256 tamper
        rp = tamper_dir / "receipts.json"
        rp.write_bytes(rp.read_bytes() + b" ")
        proc = run_tokn(tokn_bin, ["explain-video", "verify", str(tamper_dir), "--json"], ROOT)
        sha_ver = parse_json_stdout(proc, "tamper_sha")
        c.check(
            proc.returncode != 0 and sha_ver.get("passed") is False and sha_ver.get("receipt_sha256_valid") is False,
            "verify_catches_receipt_sha256_tamper",
        )

        # 11. Cross-domain generality check (powergrid IEEE 118-bus N-1 contingency receipt).
        grid_out = tmp / "powergrid_bundle"
        proc = run_tokn(
            tokn_bin,
            [
                "explain-video", "generate",
                "--domain", "powergrid",
                "--receipts", "fixtures/challenge_powergrid_receipt.json",
                "--repo-root", str(ROOT),
                "--backend", "cinema-html",
                "--out", str(grid_out),
                "--json",
            ],
            ROOT,
        )
        c.check(proc.returncode == 0, "cross_domain_powergrid_exit_zero")
        ggen = parse_json_stdout(proc, "powergrid")
        c.check(ggen.get("domain") == "powergrid" and ggen.get("mode") == "verified_receipt" and (ggen.get("verification") or {}).get("passed") is True, "cross_domain_powergrid_verified")

        # 12. v0.3.160 checks: audio_manifest.json & FocusCues, offline video scrubber, and model-agnostic realtime guard.
        c.check(ver.get("audio_verified") is True, "verify_audio_qc_gate_pass")
        sb_loaded = json.loads((bundle_dir / "storyboard.json").read_text(encoding="utf-8"))
        c.check(all(len(sc.get("focus_cues") or []) >= 1 for sc in sb_loaded.get("scenes") or []), "storyboard_all_scenes_have_focus_cues")

        if has_ffmpeg and (ROOT / "rendered" / "alderbrook_astra_cpp20.mp4").is_file():
            scrub_rel = "work/verify_scrub_tmp"
            scrub_abs = ROOT / scrub_rel
            try:
                sproc = run_tokn(
                    tokn_bin,
                    [
                        "explain-video", "scrub",
                        "rendered/alderbrook_astra_cpp20.mp4",
                        "--repo-root", str(ROOT),
                        "--interval", "12",
                        "--max-frames", "6",
                        "--out", scrub_rel,
                        "--json",
                    ],
                    ROOT,
                )
                c.check(sproc.returncode == 0, "offline_video_scrubber_exit_zero", f"rc={sproc.returncode}" if sproc.returncode == 0 else sproc.stderr.strip()[:160])
                if sproc.returncode == 0:
                    smf = parse_json_stdout(sproc, "scrub")
                    c.check(len(smf.get("frames") or []) >= 3 and (ROOT / str(smf.get("contact_sheet_html") or "")).is_file(), "offline_scrubber_frames_and_contact_sheet", f"frames={len(smf.get('frames') or [])}")
            finally:
                if scrub_abs.exists():
                    shutil.rmtree(scrub_abs, ignore_errors=True)
                work_dir = ROOT / "work"
                if work_dir.is_dir() and not any(work_dir.iterdir()):
                    work_dir.rmdir()

        rproc = run_tokn(
            tokn_bin,
            ["realtime", "check", "--kind", "delete_file", "--target", "prod.db", "--pacing", "slow", "--json"],
            ROOT,
        )
        c.check(rproc.returncode == 0, "realtime_guard_check_exit_zero")
        if rproc.returncode == 0:
            rmap = parse_json_stdout(rproc, "realtime")
            c.check(
                (rmap.get("verdict") or {}).get("decision") == "countdown_pause" and rmap.get("audit_chain_ok") is True,
                "realtime_guard_countdown_and_audit_chain",
            )

        if args.keep_out:
            print(f"\nKept rendered Alderbrook bundle at: {bundle_dir}")
            print(f"  Open interactive 60fps player: {bundle_dir / 'cinema.html'}")
            if (bundle_dir / "out" / "explainer.mp4").is_file():
                print(f"  Tier-1 Python/FFmpeg MP4:      {bundle_dir / 'out' / 'explainer.mp4'}")
            if (bundle_dir / "out" / "explainer_cpp.mp4").is_file():
                print(f"  Tier-2 C++20/FFmpeg MP4:       {bundle_dir / 'out' / 'explainer_cpp.mp4'}")

    print(f"\nSUMMARY: {c.passed} passed, {c.failed} failed")
    return 0 if c.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
