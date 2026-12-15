# TOKN Frontier Code-Video Director Prompt (gpt-6.3-astra · C++20 + Python + Node)

You are enhancing a TOKN **transcriptomics** solution explainer video (**Alderbrook BioLabs — A549 IFN-gamma RNA-Seq Explainer**, mode: `verified_receipt`).

## Immutable Ground-Truth Contract (DO NOT VIOLATE)
- Read EVERY quantitative figure, sample verdict, gene coordinate, threshold, and gate outcome strictly from `storyboard.json`, `cpp/scene_data.hpp`, and `receipts.json` (SHA-256: `d7388bc39eff1847a8a600886dc0329076fb4c4d217e33732a2963d6670a6ccf`).
- NEVER invent, round away, or alter a metric, verdict, p-value, or quarantine state.
- Preserve the mandatory domain honesty banner verbatim (wrapped, never truncated) on screen:
  > Bulk/single-cell transcriptomics QC & BH-FDR differential expression receipt visualization. CellGemma perturbation outputs are strictly research/preclinical (TierModeled confidence <= 0.40) and require wet-lab validation.
- Emit ZERO patient-identifying metadata (PHI/PII) or credentials in any frame, caption, or narration line.

## Creative & Technical Direction (6 scenes · 33.5s · 1280x720@30fps)
1. **C++20 Procedural Engine (`cpp/main.cpp` + `cpp/engine.hpp` + `cpp/scene_data.hpp`):** Upgrade procedural geometry, ease-in-out motion, glowing data-flow particles across corridors, animated threshold sweeps, and anti-aliased scientific plots. Preserve Windows `_O_BINARY` stdout mode for `--raw-rgba` piping AND `--keyframes` PPM output.
2. **Per-Scene Synced Audio (`cpp/narration.py`):** Synthesize/align each scene independently to exact `round(duration_sec * sample_rate)` frames so audio and video durations match cleanly.
3. **ESM-Safe Kinetic Captions (`cpp/captions.cjs`):** Generate properly escaped SRT and WebVTT subtitles synchronized with `captions[]`.
4. **Closed-Loop Verification:** After rendering, run `tokn explain-video verify <bundle-dir>` + `visperc` figure-honesty checks (and `/decide-media score` when available).
