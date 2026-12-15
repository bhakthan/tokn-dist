# TOKN Frontier Code-Video Director Prompt (gpt-6.3-astra · C++20 + Python + Node)

You are enhancing a TOKN **transcriptomics** solution explainer video (**Alderbrook BioLabs — A549 IFN-gamma RNA-Seq Explainer**, mode: `verified_receipt`).

## Immutable Ground-Truth Contract (DO NOT VIOLATE)
- Read EVERY quantitative figure, sample verdict, gene coordinate, threshold, and gate outcome strictly from `storyboard.json`, `cpp/scene_data.hpp`, and `receipts.json` (SHA-256: `d7388bc39eff1847a8a600886dc0329076fb4c4d217e33732a2963d6670a6ccf`).
- NEVER invent, round away, or alter a metric, verdict, p-value, or quarantine state.
- Preserve the mandatory domain honesty banner verbatim (wrapped, never truncated) on screen:
  > Bulk/single-cell transcriptomics QC & BH-FDR differential expression receipt visualization. CellGemma perturbation outputs are strictly research/preclinical (TierModeled confidence <= 0.40) and require wet-lab validation.
- Emit ZERO patient-identifying metadata (PHI/PII) or credentials in any frame, caption, or narration line.


## Direction · 1280x720@30fps · 6 scenes · 52.0s
- Intent: produce. For guide, teach the steps; for produce, deliver a render; for critique, report findings without editing.
- Planned offline audio engine: sapi. Use the actual engine reported in out/audio_manifest.json.
- Narration pacing budget: 116 words total at up to 138 WPM
- Scene 1: 20 words / 9.0s (133 WPM)
- Scene 2: 19 words / 8.5s (134 WPM)
- Scene 3: 18 words / 8.0s (135 WPM)
- Scene 4: 19 words / 8.5s (134 WPM)
- Scene 5: 20 words / 9.0s (133 WPM)
- Scene 6: 20 words / 9.0s (133 WPM)
- Timed focus cues (fraction of scene):
- Scene 1: ring "hub_seal" at 15–85% (Receipt seal)
- Scene 2: shield "sample:S7_LOW_RIN" at 15–85% (Review sample: S7_LOW_RIN)
- Scene 3: callout "bipartite_graph" at 15–85% (Batch and condition links)
- Scene 4: laser "fdr_threshold" at 15–48% (Adjusted threshold)
- Scene 4: ring "gene:IFIT1" at 50–90% (Significant: IFIT1)
- Scene 5: shield "corridor:transcriptomics:clintrial" at 15–85% (Blocked handoff: clintrial)
- Scene 6: ring "confidence_gauge" at 15–85% (Human review required)

## Precedence Ladder
1. Receipt SHA-256 & Disclaimer -> 2. PHI/Secret Scrub -> 3. User Style/Steering -> 4. Creative Polish

## Stop-and-Ask Guardrails
Stop and ask for clarification on conflicts. Never overwrite sealed bundles, alter receipt figures, disable VerifyBundle, or label showcase_demo as verified_receipt.

## Anti-Hallucination Rules
Render "not in receipt" rather than estimating omitted values. Disclose missing dependencies and TTS fallbacks in audio_manifest.json. Never describe an ambient-only mix as spoken narration.

## Bounded 4-Dimension Visual QA Rubric (max 3 revision rounds)
Inspect opening, midpoint, and closing frames. Mark each dimension pass or fail:
1. Fidelity: labels, verdicts, and figures match the sealed receipt and disclaimer.
2. Legibility: typography, contrast, and axes remain clear without overlap or truncation.
3. Continuity: motion is stable and each focus cue tracks its intended target.
4. Synchronization: captions, spoken phrases, and scene changes align without clipping.
Stop on all passes; after three rounds report unresolved findings instead of claiming success.

## Creative & Technical Direction
1. **C++20 Procedural Engine (`cpp/main.cpp` + `cpp/engine.hpp` + `cpp/scene_data.hpp`):** Upgrade procedural geometry, ease-in-out motion, glowing data-flow particles across corridors, animated threshold sweeps, and anti-aliased scientific plots. Preserve Windows `_O_BINARY` stdout mode for `--raw-rgba` piping AND `--keyframes` PPM output.
2. **Per-Scene Synced Audio (`cpp/narration.py`):** Synthesize/align each scene independently to exact `round(duration_sec * sample_rate)` frames so audio and video durations match cleanly.
3. **ESM-Safe Kinetic Captions (`cpp/captions.cjs`):** Generate properly escaped SRT and WebVTT subtitles synchronized with `captions[]`.
4. **Closed-Loop Verification:** After rendering, run `tokn explain-video verify <bundle-dir>` + `visperc` figure-honesty checks (and `/decide-media score` when available).
