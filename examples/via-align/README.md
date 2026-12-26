# VIA-align with TOKN: Fast DALI-Style 3D Protein Search & AlphaFold-Aware Triage

Requires **TOKN v0.3.171 or newer**. Steps 1–5 run **completely offline on Windows,
macOS, and Linux** with no GPU, no C++ compiler, no `mkdssp`, and no LLM API key.
Step 6 covers running the full compiled Linux C++17 `via-align` binary natively,
via Windows WSL2, or inside a hardened Docker `--sandbox`.

> **Upstream Credit & License (Intact)**
> - **VIA-align v0.3.1** — Copyright 2026 Anthropic PBC, licensed under the
>   **Apache License, Version 2.0** (`https://github.com/anthropics/via-align`,
>   introduced in [*Claude Conjectures*](https://www.anthropic.com/conjectures) ·
>   [methods](https://conjectures.claude.com/methods/via-align) ·
>   Yoon et al. 2026, bioRxiv `doi:10.64898/2026.12.17.774882`, CC BY 4.0).
> - Verbatim `LICENSE`, `NOTICE`, and `DEPENDENCIES.md` are included in
>   [`THIRD_PARTY/`](THIRD_PARTY/) and embedded inside every `tokn` binary
>   (`tokn via-align license` / `tokn via-align credits`).
> - Example PDB entries [`data/1mbo.cif`](data/1mbo.cif) (sperm whale myoglobin)
>   and [`data/1ash.cif`](data/1ash.cif) (*Ascaris* hemoglobin) come from the
>   wwPDB under **CC0 1.0** (excluded from Apache-2.0).

---

## Visual Guide: Usage & End-to-End Process

### 1. Practitioner Workflow — Using VIA-align with TOKN

![Using VIA-align with TOKN — Complete Practitioner Workflow](assets/via-align-usage.webp)
*Two-track workflow: immediate offline AlphaFold/DALI diagnostics on every OS alongside full C++ search, database indexing, 3D superposition, and StructBio agent integration.*

### 2. Scientific Pipeline — VIA-align + AlphaFold-Aware Process

![VIA-align + AlphaFold-Aware Process Architecture](assets/via-align-process.webp)
*Five-stage process from AlphaFold2/AF3 preflight and PAE rigid-domain segmentation through VIA-align's 3-stage engine into non-destructive per-block confidence triage.*

---

## Quick Run (Offline Verification Script)

From this directory:

```powershell
# Windows / PowerShell
.\run-example.ps1
```

```bash
# Linux / macOS / WSL
chmod +x run-example.sh
./run-example.sh
```

---

## Step-by-Step Walkthrough

### Step 1 — Preflight External Dependencies Up Front

```bash
tokn via-align doctor
```

Checks your OS/architecture, native Linux / WSL2 / Docker backends, `via-align`
binary & processor engines, `mkdssp >= 4.3` (explicitly catching Ubuntu 24.04's
incompatible `4.2`), and build prerequisites (`g++ >= 11`, rejecting clang), plus
Anthropic's sandboxing note for untrusted PDB/mmCIF inputs.

### Step 2 — Print Verbatim Licenses, `NOTICE`, and Academic Citations

```bash
tokn via-align license
tokn via-align credits
```

Prints the unaltered Apache License 2.0 text, upstream `NOTICE` (Anthropic PBC,
wwPDB CC0-1.0, DeepMind AlphaFold DB v4 CC BY 4.0, ECOD/SCOPe/CATH/TED/Pfam, Sun
Microsystems 1993 `fdlibm`), `DEPENDENCIES.md`, and BibTeX citations for
VIA-align, Claude Conjectures, AlphaFold2/AF3, DALI, TM-score, lDDT, and DSSP 4.

### Step 3 — Evaluate Real wwPDB Structures Offline (`1MBO` vs `1ASH`)

Compare sperm whale myoglobin (`data/1mbo.cif`, 153 aa) against *Ascaris*
hemoglobin (`data/1ash.cif`, 147 aa — only **15.1% sequence identity** yet
classic globin fold homology!) using the exact blocks from upstream `example.tsv`:

```bash
tokn via-align score data/1mbo.cif data/1ash.cif \
  --blocks "3-1:17,20-22:30,51-52:30,81-85:15,96-101:25,123-126:22"
```

Expected output (`engine: tokn-go-diagnostics` — honest pure-Go offline geometry):
- **Aligned pairs:** `139`
- **DALI Z-score (whole-chain diagnostic):** `17.45`
- **All-pair RMSD:** `2.00 Å`
- **Core-fit pairs ($\le 4.0\,\text{Å}$):** `132` pairs at `1.67 Å`
- **TM-score (at selected fit):** `0.79` (query) / `0.82` (target)
- **lDDT-CA (per-residue):** `0.75`
- **Sequence identity:** `15.1%`

### Step 4 — Inspect an AlphaFold3 Two-Domain Structure + PAE Before Searching

```bash
tokn via-align inspect data/af3_two_domain_demo.pdb \
  --pae data/af3_two_domain_pae.json \
  --af3-summary data/af3_two_domain_summary.json
```

Observe how TOKN diagnoses predicted structures before you spend compute searching:
- **AlphaFold DB pLDDT bands:** Domain 1 (`91.5` very high) vs Domain 2 (`61.2` low confidence).
- **Stage 1 Viterbi mask preview (`T=62`, `SWITCH=300`, `MARGIN=3`):** Shows exact kept vs excised disordered stretches.
- **AF3 token-indexed PAE segmentation (`token_chain_ids` / `token_res_ids`):** Detects **2 rigid domains** (`[0..39]` and `[40..79]`) separated by **1 flexible linker** (`inter-domain PAE = 24.0 Å > 15 Å`) and warns that whole-chain inter-domain orientation is unconstrained.
- **AF3 summary confidence:** Reports `pTM = 0.74`, `ipTM = 0.42 (< 0.60 interface warning)`.

### Step 5 — AlphaFold-Aware Hit Triage on Search Results

```bash
tokn via-align analyze data/af3_demo_hits.tsv \
  --query data/af3_two_domain_demo.pdb \
  --pae data/af3_two_domain_pae.json \
  --af3-summary data/af3_two_domain_summary.json \
  --markdown
```

Compare how TOKN classifies the three hits without dropping any of them:
1. **`ref_domain1_homolog`** (`score+z = 27.20`, residues `3..38`): **High-confidence homolog**, entirely inside high-pLDDT Domain 1 (`mean pLDDT = 91.5`, intra-domain `PAE = 2.4 Å`).
2. **`cross_linker_candidate`** (`score+z = 16.60`, residues `21..80`): **Candidate — inspect 3D**, flagged with `caution_interdomain_pae` (exact aligned-pair `PAE > 15 Å` across the Domain 1 / Domain 2 hinge!) and `caution_low_plddt` (aligned block reaches into Domain 2).
3. **`weak_helical_lead`** (`score+z = 6.80`, residues `45..76`): **Weak lead**, flagged with `caution_low_plddt` (`mean pLDDT = 61.2`) and `caution_helical_repeat`.

### Step 6 — Running the Full Compiled C++ `via-align` Engine (Linux / WSL2 / Docker `--sandbox`)

Once `tokn via-align doctor` reports `Ready: true` (or inside a local Docker image
built from `anthropics/via-align` with `mkdssp >= 4.3`):

```bash
# Pairwise DALI alignment with 3D superposed PDBs
tokn via-align align data/1mbo.cif data/1ash.cif --alignment --superpose superposed/

# Search a query against a folder or prebuilt DB with AlphaFold PAE fusion
tokn via-align search data/af3_two_domain_demo.pdb targets_db/ \
  --min-z 4 --max-hits 1000 --pae data/af3_two_domain_pae.json

# Hardened Docker sandbox for untrusted PDB/mmCIF inputs
tokn via-align --sandbox --docker-image tokn-via-align:local \
  align data/1mbo.cif data/1ash.cif --alignment

# Build reusable DB + search index + all-vs-all packed VIATAB3 table
tokn via-align createdb structures/ my_db --input-kind predicted
tokn via-align createindex my_db
tokn via-align allvsall my_db out_table --table --max-hits 1000 --work work_dir/
tokn via-align lookup out_table CHAIN_NAME --min-z 4
```

### Step 7 — Interactive StructBio Agent Mode (Optional)

When you have a configured LLM provider (see `.env.example`):

```bash
tokn agent-repl --mode structbio
# Inside the REPL:
/learn via-align
/via-align data/1mbo.cif data/1ash.cif
```

Six mode-gated, raw-data-protected agent tools (`via_align_preflight`,
`via_align_inspect_structure`, `via_align_align`, `via_align_search`,
`via_align_analyze_hits`, `via_align_license_credits`) become active only in
`structbio` mode.

---

## Files in This Example

| Path | Description | License / Provenance |
|---|---|---|
| `assets/via-align-usage.webp` | Practitioner workflow infographic (`gpt-image-2.6`) | TOKN example asset |
| `assets/via-align-process.webp` | 5-stage VIA-align + AlphaFold process infographic (`gpt-image-2.6`) | TOKN example asset |
| `data/1mbo.cif`, `data/1ash.cif` | wwPDB entries `1MBO` & `1ASH` | wwPDB **CC0 1.0** |
| `data/1mbo_1ash_example.tsv` | Upstream reference alignment output | Anthropic PBC (**Apache-2.0**) |
| `data/af3_two_domain_*`, `af3_demo_hits.tsv` | Synthetic 80-aa AF3 two-domain PDB, token PAE, summary & TSV | Synthetic demo fixture |
| `THIRD_PARTY/VIA-ALIGN-{LICENSE,NOTICE,DEPENDENCIES.md}` | Verbatim upstream Apache-2.0 legal & dependency notices | Anthropic PBC (**Apache-2.0**) |
| `run-example.ps1`, `run-example.sh` | Offline runnable verification scripts | TOKN example |
| `.env.example`, `.gitignore` | Prescriptive placeholder env template & public-repo hygiene | TOKN example |
