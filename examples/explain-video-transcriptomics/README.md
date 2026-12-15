# Code-First Solution Explainer Videos (`tokn explain-video` / `/explain-video`)

> **Alderbrook BioLabs (Fictitious Org Example)** — Synthetic, non-sensitive
> bulk RNA-seq and power-grid fixtures only. No real patient data, credentials,
> or production endpoints are included.

**Minimum TOKN version:** `v0.3.160` ([latest release](https://github.com/bhakthan/tokn-dist/releases/latest))
**Offline?** Yes — 100% air-gap offline (no API keys, no model calls required).
**License tier:** Community (works out of the box with zero license setup).

![A verified RNA-seq receipt carries a quarantined sample and blocked clinical handoff into a four-tier video studio. Verify checks hashes and audio; scrub shows frames.](assets/explain-video-transcriptomics-overview.webp)

*Alderbrook BioLabs preserves the `S7_LOW_RIN` quarantine and `clintrial` block in the storyboard. `clipped: false` describes the audio, not the validity of a clinical claim.*

## Why this walkthrough exists

When a scientific or regulated workflow finishes, prose logs and raw JSON files
are hard for multidisciplinary reviewers to inspect at a glance — yet asking an
unconstrained video model to "animate our RNA-seq results" risks hallucinated
p-values, dropped quarantine warnings, or leaked identifiers.

TOKN's **Code-First Solution Explainer Video Studio** (`tokn explain-video` and
`/explain-video`) solves this across **all 40 TOKN domains** by compiling
verified JSON receipts into a SHA-256-sealed `StoryboardSpec` and emitting four
progressive, inspectable code renderers:

| Tier | Backend | What it emits | External deps |
|---|---|---|---|
| **Tier 0** | `cinema-html` | Standalone 60fps HTML5 Canvas player (`cinema.html`) with lossless receipt inspector & non-looping WebM export | **None** (any browser, works over `file://`) |
| **Tier 1** | `python-ffmpeg` | Pure-stdlib Python 5×7 bitmap-font renderer (`python/render_explainer.py`) → 1280×720 PPM keyframes + WAV + `out/explainer.mp4` | Python 3.9+ (FFmpeg optional for MP4) |
| **Tier 2** | `cpp-engine` | Generated typed `cpp/scene_data.hpp` + zero-dep C++20 engine (`cpp/engine.hpp`, `cpp/main.cpp` with Windows `_O_BINARY` streaming) + synced `cpp/narration.py` + ESM-safe `cpp/captions.cjs` (SRT/WebVTT) → `out/explainer_cpp.mp4` | `g++` or `clang++` + Python + Node + FFmpeg |
| **Tier 3** | `prompt` | Receipt-pinned director prompts (`astra_director_prompt.md`, `astra_3d_blender_prompt.md`) for frontier coding/3D models such as `gpt-6.3-astra` | Optional frontier model |

## The human scenario

Dr. Maya Lin (Lead Computational Biologist at Alderbrook BioLabs) has just
completed a 7-sample human `A549` IFN-γ vs Vehicle polyA bulk RNA-seq run
through TOKN's `transcriptomics` harness and its 8-corridor bio-clinical mesh:

- **QC & Quarantine:** 6 samples passed (`RIN 8.1–8.8`, `ANALYSIS_READY`), while
  degraded sample `S7_LOW_RIN` (`RIN 3.8`, `rRNA 31.2%`) was **QUARANTINED**
  fail-closed before differential expression.
- **Batch Design:** A balanced 2×2 `Batch_A`/`Batch_B` × `Vehicle`/`IFNg_24h`
  connected bipartite graph confirmed contrast identifiability.
- **Differential Expression:** 18,420 hypotheses tested with DESeq2
  median-of-ratios + Welch Student-t + Benjamini–Hochberg FDR (`padj <= 0.05`,
  `|log2FC| >= 1.0`) yielded 7 significant genes (`IFIT1`, `ISG15`, `MX1`,
  `CXCL10`, `STAT1`, `BCL2`, `MYC`).
- **8-Corridor Bio-Clinical Mesh:** `compbio` and `genomics` inbound handoffs
  passed; outbound handoffs to `compbio`, `oncology`, `precmed`, `drugdisc`, and
  `neurosci` passed; `transcriptomics → clintrial` **HARD-BLOCKED** an
  unvalidated surrogate endpoint promotion.

Maya wants to present a 33.5-second animated visual briefing to Dr. Priya Raman
(Translational Oncology) where **every bar, gene coordinate, threshold line, and
blocked corridor is cryptographically bound to the verified receipt**.

---

## Rendered Live Showcase Outputs (Ready to Watch & Listen)

This folder ships the **actual live-rendered narrated videos and source**
produced with TOKN `v0.3.160` against `fixtures/alderbrook_rnaseq_receipt.json`
(receipt SHA-256 `d7388bc39eff...`), including **offline spoken voiceover
narration mixed over a sidechain-ducked stereo ambient soundtrack**, timed
visual **Focus Cues**, and a **zero-dependency C++20 procedural 2D/3D animation
engine authored by `gpt-6.3-astra`** from `rendered/astra_director_prompt.md`:

| Artifact | Engine / Tier | Format & Size | How to inspect |
|---|---|---|---|
| **[`rendered/alderbrook_astra_cpp20.mp4`](rendered/alderbrook_astra_cpp20.mp4)** | **Tier 2/3 — `gpt-6.3-astra` C++20 + Offline Spoken TTS** (`rendered/cpp/{engine.hpp,main.cpp}` + `narration.py`) | 1280×720 @ 30fps H.264 High + stereo AAC (spoken narration + ducked ambient bed) · 52.00s · 6.1 MB | Download / play with sound on, or rebuild via `rendered/cpp/build.ps1` (`build.sh`) |
| **[`rendered/alderbrook_tier1_python.mp4`](rendered/alderbrook_tier1_python.mp4)** | **Tier 1 — TOKN pure-stdlib Python + Offline Spoken TTS + FFmpeg** (`rendered/python/render_explainer.py`) | 1280×720 @ 30fps H.264 + stereo AAC · 52.00s · 1.3 MB | Baseline deterministic narrated output produced directly by `tokn explain-video generate --render` |
| **[`rendered/cinema.html`](rendered/cinema.html)** | **Tier 0 — TOKN HTML5 Canvas Cinema** | Standalone 60fps interactive player + Web Speech preview + audio-mixed WebM export + keyboard controls + click-to-provenance · 64 KB | Open directly in any browser over `file://` (zero dependencies) |
| **[`rendered/audio_manifest.json`](rendered/audio_manifest.json)** | **Audio Provenance & QC Receipt** | Engine (`sapi`), voice, WAV SHA-256, per-scene spoken vs slot duration, peak/RMS dBFS, `clipped: false` | Verified automatically by `tokn explain-video verify` |
| **[`rendered/cpp/captions.vtt`](rendered/cpp/captions.vtt)** · **[`captions.srt`](rendered/cpp/captions.srt)** | **Speech-Proportional Kinetic Captions** (`rendered/cpp/captions.cjs`) | 13 speech-timed subtitle cues | Load alongside either MP4 in VLC / browser |
| **[`rendered/cpp/engine.hpp`](rendered/cpp/engine.hpp)** · **[`main.cpp`](rendered/cpp/main.cpp)** · **[`scene_data.hpp`](rendered/cpp/scene_data.hpp)** | **Zero-dep C++20 Source** (authored by `gpt-6.3-astra`) | Compiles with `g++ -std=c++20 -O2 -Wall -Wextra` (zero warnings) | Reads every metric, coordinate, FocusCue, verdict, and SHA-256 strictly from `scene_data.hpp` |

Verify the checked-in `rendered/` bundle — or scrub `alderbrook_astra_cpp20.mp4`
into a timestamped SHA-256 frame contact sheet offline — at any time:

```bash
tokn explain-video verify rendered
tokn explain-video scrub rendered/alderbrook_astra_cpp20.mp4 --interval 8 --out work/scrub
```

### Actual Frames Captured from `rendered/alderbrook_astra_cpp20.mp4` (with Timed Focus Cues)

| Scene 1 — 3D Double-Helix Hero (`hub_seal` cue) | Scene 2 — RNA-Seq QC & Quarantine (`S7_LOW_RIN` cue) |
|---|---|
| ![Scene 1: 3D Double-Helix Hero](rendered/previews/scene_01_title_3d_helix.webp) | ![Scene 2: RNA-Seq QC & Quarantine](rendered/previews/scene_02_qc_quarantine.webp) |

| Scene 3 — Bipartite Batch Topology (`bipartite_graph` cue) | Scene 4 — BH-FDR Volcano Plot (`fdr_threshold` & `IFIT1` cues) |
|---|---|
| ![Scene 3: Bipartite Batch Topology](rendered/previews/scene_03_bipartite_batch.webp) | ![Scene 4: BH-FDR Volcano Plot](rendered/previews/scene_04_volcano_bh_fdr.webp) |

| Scene 5 — 8-Corridor Bio-Clinical Mesh (`clintrial` HARD-BLOCK cue) | Scene 6 — Tamper-Evident Receipt Summary (`confidence_gauge` cue) |
|---|---|
| ![Scene 5: 8-Corridor Bio-Clinical Mesh](rendered/previews/scene_05_corridors_mesh.webp) | ![Scene 6: Tamper-Evident Receipt Summary](rendered/previews/scene_06_verdict_scorecard.webp) |

*Every frame above is rendered straight from pure standard C++20 (`rendered/cpp/engine.hpp` + `main.cpp`, zero external graphics or font libraries) reading the verified Alderbrook BioLabs receipt (`d7388bc39eff...`) generated by TOKN `v0.3.160`, paired with offline spoken voiceover and sidechain-ducked stereo audio.*

---

## Step 1 — Preflight your local studio (`doctor`)

**Windows (PowerShell):**

```powershell
$env:TOKN_NO_REGISTER = "1"
$env:TOKN_NO_UPDATE_CHECK = "1"
tokn explain-video doctor --model gpt-6.3-astra
```

**macOS / Linux (bash):**

```bash
export TOKN_NO_REGISTER=1 TOKN_NO_UPDATE_CHECK=1
tokn explain-video doctor --model gpt-6.3-astra
```

`doctor` lists every tier (`READY` vs `UNAVAILABLE`) and names every optional
external dependency up front with copy-pasteable install commands. Tier 0
(`cinema-html`) is **always READY** even on a completely disconnected machine.

---

## Step 2 — Worked Example: Render & verify the Alderbrook RNA-seq explainer

Compile `fixtures/alderbrook_rnaseq_receipt.json`, render locally (`--render`),
and run the closed-loop verification gate:

**Windows (PowerShell):**

```powershell
tokn explain-video generate `
  --domain transcriptomics `
  --receipts fixtures/alderbrook_rnaseq_receipt.json `
  --backend all `
  --model gpt-6.3-astra `
  --title "Alderbrook BioLabs — A549 IFN-gamma RNA-Seq Explainer" `
  --out work/alderbrook `
  --render

tokn explain-video verify work/alderbrook
```

**macOS / Linux (bash):**

```bash
tokn explain-video generate \
  --domain transcriptomics \
  --receipts fixtures/alderbrook_rnaseq_receipt.json \
  --backend all \
  --model gpt-6.3-astra \
  --title "Alderbrook BioLabs — A549 IFN-gamma RNA-Seq Explainer" \
  --out work/alderbrook \
  --render

tokn explain-video verify work/alderbrook
```

What you get inside `work/alderbrook/`:

1. **`cinema.html`** — Open it directly in Chrome, Edge, Firefox, or Safari.
   Scrub across all 6 scenes, inspect the `[VERIFIED RECEIPT]` badge, expand the
   lossless raw JSON Receipt Inspector (confirming 64-bit `run_id: 9007199254740993`
   is preserved verbatim), or click **Export WebM Video** for a deterministic
   non-looping browser recording.
2. **`out/explainer.mp4`** (when Python + FFmpeg are installed) — 1280×720
   H.264/AAC MP4 rendered from the pure-stdlib Python 5×7 bitmap-font engine
   (`out/keyframes/scene_01.ppm .. scene_06.ppm` + `out/narration_pulse.wav`).
3. **`cpp/captions.srt` & `cpp/captions.vtt`** (when Node is installed) —
   escaped, timeline-synced subtitles generated by ESM-safe `cpp/captions.cjs`.
4. **Tier 2 C++20 native build** (when `g++` or `clang++` + FFmpeg are
   installed):

```powershell
# Windows PowerShell
.\work\alderbrook\cpp\build.ps1
# Produces work\alderbrook\out\explainer_cpp.mp4 (1,005 frames @ 30fps, exact 33.50s A/V sync)
```

```bash
# macOS / Linux
bash work/alderbrook/cpp/build.sh
```

5. **Tier 3 Astra director prompts:** Inspect
   `work/alderbrook/astra_director_prompt.md` and
   `work/alderbrook/astra_3d_blender_prompt.md` — both pin the exact receipt
   SHA-256 so a frontier model (`gpt-6.3-astra`) can elevate the 2D/3D visuals
   without altering a single measurement.

---

## Step 3 — Guided Proof: Native adapters, PHI refusal & tamper detection

Run the automated Python primary verifier (and optional Go companion) to prove
all fail-closed safety guarantees live against your `tokn` binary:

```bash
# Primary verifier (Python 3.9+ stdlib only — cleans up temp dirs automatically)
python verify_explain_video.py

# Or keep the rendered bundle in work/alderbrook_live so you can open cinema.html / MP4s:
python verify_explain_video.py --keep-out work/alderbrook_live

# Optional Go companion verifier (Go 1.21+ stdlib only)
go run ./verify_explain_video_go/main.go
```

What the verifiers prove end to end:

- **Native tool adapter (`fixtures/native_de_receipt.json`):** Feeds a raw
  `run_differential_expression` Bonferroni output (`fwer_p`, `genes_tested: 12000`)
  and verifies TOKN emits ONLY the 3 receipt-backed scenes (title + volcano +
  scorecard) with zero fabricated QC, batch, or corridor claims.
- **Explicit showcase disclosure:** Running without `--receipts` labels the
  bundle `mode: "showcase_demo"` and stamps `[SYNTHETIC DEMO]` visibly on screen.
- **Fail-closed PHI scrub (`fixtures/phi_leak_receipt.json`):** Refuses a
  receipt containing `patient_id` and a synthetic SSN (`000-00-0000`) with a
  non-zero exit and **zero files written**.
- **Two-layer tamper detection:** `tokn explain-video verify` fails closed on
  BOTH a 1-byte mutation to `receipts.json` (`receipt_sha256_valid: false`) AND
  a semantic lie in `storyboard.json` (`sample_count: 999`, `total_duration_sec: 999.0`
  while `receipts.json` remains untouched → `semantic_consistent: false`).

---

## Step 4 — Problem-Only Challenge (Cross-Domain Generality)

Now apply `/explain-video` to a completely different TOKN domain using
`fixtures/challenge_powergrid_receipt.json` (an IEEE 118-bus N-1 thermal and
voltage contingency receipt for **Northstar ISO**):

1. Generate a `powergrid` explainer bundle into `work/northstar_grid` using
   `--domain powergrid --receipts fixtures/challenge_powergrid_receipt.json`.
2. Open `work/northstar_grid/cinema.html` and confirm the `breaker_interlock_gate`
   `[BLOCKED]` finding is surfaced first (never truncated behind passing gates).
3. Run `tokn explain-video verify work/northstar_grid` and confirm all 5 checks
   return `[PASS]`.

## Using inside an interactive TOKN session

Inside `tokn agent-repl --mode transcriptomics` (or any of the 40 domain modes),
the same studio is available as a slash command (aliases `/xvid`, `/explainer`,
`/video-explain`) and as a built-in interactive lesson:

```text
/learn explain-video
/explain-video status
/explain-video generate --receipts fixtures/alderbrook_rnaseq_receipt.json --backend all --render
/explain-video verify .tokn/explainers/transcriptomics-<hash>
```

## Cleanup

Delete any local scratch outputs before finishing:

```powershell
Remove-Item -Recurse -Force work -ErrorAction SilentlyContinue
```
