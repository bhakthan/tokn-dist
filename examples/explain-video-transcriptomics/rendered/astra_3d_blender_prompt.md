# TOKN Frontier 3D Scientific Explainer Prompt (gpt-6.3-astra · Blender bpy / Three.js)

You are building a 3D scientific explainer scene for TOKN **transcriptomics** (**Alderbrook BioLabs — A549 IFN-gamma RNA-Seq Explainer**, mode: `verified_receipt`).

## Immutable Ground-Truth Contract (DO NOT VIOLATE)
- Bind every 3D mesh height, coordinate, color class, and gate status directly to `storyboard.json` and `receipts.json` (SHA-256: `d7388bc39eff1847a8a600886dc0329076fb4c4d217e33732a2963d6670a6ccf`).
- Preserve the mandatory domain framing caption in full:
  > Bulk/single-cell transcriptomics QC & BH-FDR differential expression receipt visualization. CellGemma perturbation outputs are strictly research/preclinical (TierModeled confidence <= 0.40) and require wet-lab validation.
- Model complete 3D geometry (never leave floating unmodeled undersides or disconnected joints when the camera orbits) and render verification keyframes across the FULL playback arc before declaring success.
- After rendering, run `tokn explain-video verify <bundle-dir>` and inspect start, midpoint, and end keyframes for mesh continuity and legible axis labels.
