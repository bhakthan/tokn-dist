# Example: Connectomics

> Walk a synthetic mini-connectome from EM segmentation QC to a receipt-backed release, then through circuit, comparative, and functional-claim gates, keeping structure, inference, statistics, and physiology apart.

A general-purpose model asked to "analyse this connectome" will produce a fluent story. The `connectomics` mode gives the model a different job. Each analytic decision runs through one of 18 deterministic `conn_*` tools, is checked by a gate, and leaves a receipt. The status you report comes from a tool result, not from the model's reading of the numbers.

Every file in this example is synthetic. The neuron IDs are invented, the geometry is illustrative, and several numbers are chosen to exercise a gate. Nothing here measures a real brain. The design is informed by the evidence practices used for *Drosophila* male CNS, zebrafish, *C. elegans*, and human cortical-resection work, but the example makes no claim about any of those systems.

| Step | Tools (`conn_*`) | What the gate decides |
|---|---|---|
| 1 | status, `/learn` | Where the case stands |
| 2 | `conn_validate_resolution`, `conn_plan_campaign` | Whether a modality can support the question |
| 3 | `conn_parse_swc_skeleton`, `conn_split_axon_dendrite` | Whether morphology and polarity are computed, not assumed |
| 4 | `conn_evaluate_segmentation`, `conn_prioritize_proofreading`, `conn_validate_graph`, `conn_advance_lifecycle` | Whether a graph version can be released |
| 5 | `conn_compute_maxflow`, `conn_effective_connectivity`, `conn_derive_consensus_nt`, `conn_match_morphology`, `conn_evaluate_column_modules` | What structural and transmitter claims the data can carry |
| 6 | `conn_compare_specimens` | Whether two pinned datasets differ, after calibration and FDR control |
| 7 | `conn_audit_functional_claim`, `conn_check_human_ethics`, `conn_build_neuroglancer_state`, `conn_export_provenance` | Whether a claim is allowed, and whether a human-tissue case is cleared |
| 8 | Subagents, hooks, slash commands, air-gap | Which parts run locally and who checks what |

## 0. What you need

| Requirement | Why | Check |
|---|---|---|
| TOKN v0.3.151 or newer | Includes the connectomics domain and the `conn_*` tool surface used here | `tokn version` |
| 14-day trial (`tokn license trial`) | `--mode connectomics` requires `domains:connectomics`. One trial per machine. | `tokn license features` lists `domains:connectomics` or `domains:*` |
| A model, optional | Natural-language prompts and the agent-only tools need one. The `/conn-*` slash commands run without one. | `tokn doctor --provider <name>` |
| Ollama or llama.cpp, optional | Keeps prompts and tool results on your machine | Step 1b |

Without a trial, the mode refuses to start and says so. On a machine where the trial has ended, `tokn agent-repl --mode connectomics` prints *"The connectomics domain plug requires a TOKN trial or paid license"* and exits.

**What leaves your machine:** with a hosted provider, the prompts, the files the agent reads, and the tool results go to that provider. With Ollama, llama.cpp, or `--air-gap`, they stay local.

**Flag placement:** `--mode` is a flag on `tokn agent-repl` and `tokn agent-run`, for example `tokn agent-repl --mode connectomics`.

## Files in this example

| Path | Used in | Contents |
|---|---|---|
| [`sample_connectomics.json`](sample_connectomics.json) | Setup | Project calibration: stricter governance floors and a named dataset-pair preset |
| [`data/neuron_aotu.swc`](data/neuron_aotu.swc) | Step 3 | Nine-node SWC skeleton: multipoint soma, bifurcation, one twig |
| [`data/polarity_input.json`](data/polarity_input.json) | Step 3 | Same neuron in physical micrometres, with synapse sites and one directed contact |
| [`data/segmentation_eval.json`](data/segmentation_eval.json) | Step 4 | Twelve-voxel ground-truth and prediction labels, with skeleton edges |
| [`data/proofreading_queue.json`](data/proofreading_queue.json) | Step 4 | Seven orphan fragments |
| [`data/circuit_graph.json`](data/circuit_graph.json) | Step 4 | Version-pinned graph: directed contacts, completeness, residual error |
| [`data/specimen_comparison.json`](data/specimen_comparison.json) | Step 6 | Hemisphere-level observations for four edges |
| [`data/neuroglancer_request.json`](data/neuroglancer_request.json) | Step 7 | Pinned viewer state with segment IDs above 2^53 |
| [`prompts/walkthrough_prompts.md`](prompts/walkthrough_prompts.md) | All | Copy-paste slash commands (Section A) and agent prompts (Section B) |
| [`.env.example`](.env.example) | Setup | Cloud and local provider options, with placeholders only |

## 1. Set up a scratch workspace

TOKN writes `.nospace/` state into the working folder, so run the walkthrough outside this repository. The project calibration file must be at `.nospace/connectomics.json` in that folder.

**PowerShell**

```powershell
Copy-Item -Recurse examples\connectomics $HOME\connectomics-run
Set-Location $HOME\connectomics-run
New-Item -ItemType Directory -Force .nospace | Out-Null
Copy-Item sample_connectomics.json .nospace\connectomics.json
$env:TOKN_NO_REGISTER = "1"
$env:TOKN_NO_UPDATE_CHECK = "1"
```

**Bash**

```bash
cp -r examples/connectomics ~/connectomics-run
cd ~/connectomics-run
mkdir -p .nospace && cp sample_connectomics.json .nospace/connectomics.json
export TOKN_NO_REGISTER=1 TOKN_NO_UPDATE_CHECK=1
```

Set your provider variables in the shell, as shown in `.env.example`. Do not commit a populated `.env`.

### The project calibration

`sample_connectomics.json` tightens the operator baseline. TOKN merges a project file in the restrictive direction only: thresholds take the stricter of the two values, and the IRB and re-identification checks cannot be switched off by a checkout.

| Setting | Baseline | This example | Effect |
|---|---|---|---|
| `min_presyn_completeness` | 0.80 | 0.90 | Presynaptic completeness must reach 90% before release |
| `min_postsyn_completeness` | 0.35 | 0.40 | Postsynaptic completeness floor |
| `min_connection_completeness` | 0.30 | 0.35 | Connection completeness floor |
| `proofreading_min_synapses` | 100 | 120 | Fragments at or above this size need a human pass |
| `noise_edge_min_synapses_a` / `_b` | 1 | 2 | Sparse edges are filtered before testing |
| `min_relative_effect_pct` | 30 | 40 | Calibrated effect floor for comparisons |
| `nt_confidence_cutoff` | 0.50 | 0.70 | Transmitter calls need higher confidence |
| `neuron_min_presynapses_for_nt` / `type_min_presynapses_for_nt` | 50 / 100 | 60 / 120 | Sample floors for transmitter assignment |
| `synapse_confidence_cutoff` | 0.50 | 0.60 | Minimum synapse-prediction confidence |
| `require_irb_for_human_tissue`, `disallow_reidentification` | true | true | Cannot be relaxed by a project file |
| `dataset_pair_presets` | built-in presets | adds `synthetic-cns_a_to_b` | Named, directional calibration with a stated basis |

The file also sets `model_routing`, which prefers a local model for `circuit_analysis` and a hosted model for `epistemic_audit`. Routing chooses who does a task. It never replaces a gate. The file is strictly decoded, so an unknown key stops the load with an error.

## 1b. Optional: an air-gapped local model

Skip this section if you only need the `/conn-*` commands, which run without a model.

**Ollama**

```bash
ollama pull qwen2.5-coder:32b          # or a smaller tag such as :7b on modest hardware
export NOSPACE_MODEL_PROVIDER=ollama
export NOSPACE_MODEL_NAME=qwen2.5-coder:32b
export OLLAMA_BASE_URL=http://127.0.0.1:11434
tokn doctor --provider ollama
```

**llama.cpp (GGUF)**

```bash
llama-server -m /path/to/model.gguf --port 8080
export NOSPACE_MODEL_PROVIDER=gguf
export NOSPACE_MODEL_NAME=<the model id the server reports>
export GGUF_SERVER_URL=http://127.0.0.1:8080
tokn doctor --provider gguf
```

PowerShell users set the same names with `$env:NAME = "value"`. Add `--air-gap` to `tokn agent-repl` or `tokn agent-run` to disable web fetch, browser, skill fetch, and telemetry.

## Step 1: Launch the mode and orient

```powershell
tokn agent-repl --mode connectomics --repo-root . --permission-mode default
```

`--permission-mode default` asks before any edit or mutating command, so you approve every file the agent writes.

In the REPL:

```text
/conn-status
```

Observed output on a fresh case:

```text
Connectomics Case Status
  Lifecycle Stage  : SPECIMEN_INTAKE
  Specimen Species : (unregistered) (human=false, ethics_authorized=false)
  Modality         : (unregistered) (destructive=false, consumes=false, retains_sections=false)
  Pinned Dataset   : (none pinned yet)
  Released Pin     : (not released)
  Gate Receipts    : 0 recorded (0 analysis receipts)
  Installed Surface: 18 conn_* tools, 6 gates, 6 hooks, 3 subagents
  Configured Mods  : fib_sem, liconn_optical, multibeam_sem, ss_tem, xray_holotomography
```

`/conn-status` reports the live case, so it always shows the current stage and pin. Next, read the built-in lesson, which works offline:

```text
/learn connectomics
```

From a shell, confirm the domain is registered in the introspection contract:

```powershell
tokn introspect modes | Select-String connectomics
```

## Step 2: Campaign and modality planning

The question is not which microscope is best. It is what each route costs and what it rules out. Two things matter here: whether tissue is consumed, and whether retained sections can be re-imaged. Run the Step 2 lines in `prompts/walkthrough_prompts.md`.

**Resolution gates**

| Route | Voxel | Gate outcome | Same-specimen re-imaging |
|---|---|---|---|
| FIB-SEM | 8 × 8 × 8 nm | **block** (tissue-consuming milling); warn (destructive) | Blocked |
| Multi-beam SEM | 4 × 4 × 30 nm | warn: anisotropy above 2:1; retained sections may be re-imaged; fixation is fatal | Allowed on retained sections, with a warning |
| LICONN expansion optical | 100 nm in the expanded frame, factor 10 ± 5% | no block; warn (destructive preparation) | Not applicable |
| ssTEM with live perturbation planned | 4 × 4 × 45 nm | **block**: live perturbation after fatal imaging requires a homologous specimen | Not applicable |

The ssTEM row is the negative check in the prompts file. After fatal imaging the same animal cannot be perturbed alive, so the gate asks for a homologous-specimen validation first.

**Planning budget** for a 60 µm cube, planner defaults:

| Route | Voxels | Raw storage | Scope time | Baseline proofreading effort |
|---|---|---|---|---|
| FIB-SEM (8 nm) | 4.2 × 10¹¹ | 0.84 TB | 0.12 h | 1,406 h |
| Multi-beam SEM (4 × 4 × 30 nm) | 4.5 × 10¹¹ | 0.90 TB | 0.13 h | 1,500 h |
| LICONN (10 nm physical) | 2.2 × 10¹¹ | 0.43 TB | 0.06 h | 720 h |

These are defaults. For a real budget, pass your measured `acquisition_voxels_per_second`, `raw_bytes_per_voxel`, and error rates to `/conn-plan`. The planner does not choose the modality for you.

## Step 3: Morphology and compartment polarity

### 3a. Parse the skeleton

The fixture is a seven-column SWC in expanded-frame micrometres, with `expansion_factor` 4.0. Physical length is the coordinate divided by 4. Two soma samples (nodes 1 and 2) form one biological soma. The reconstruction leaves neurite type generic (3) on purpose, so compartment polarity has to come from synapse flow in 3b, not from the label.

`/conn-swc` returns the physical-frame skeleton. The key fields:

```text
coordinate_frame        : physical_um
expansion_factor        : 4
cable_length_um         : 43.2
branch_points           : [4, 6]
terminal_tips           : [7, 8, 9]
twig_pruning_count      : 1      (node 8, about 3.6 µm, below the 5 µm twig threshold)
soma_sample_count       : 2
biological_soma_count   : 1
soma_outside_volume     : false
```

### 3b. Split axon and dendrite

`/conn-polarity` computes Schneider-Mizell directional flow centrality from the soma outward. It cuts the flow at its proximal plateau and then scores how well inputs and outputs separate with an exact site-entropy Segregation Index (SI). The SI is 1 when compartments separate perfectly and 0 when they are mixed.

```text
polarity_status        : polarized
cut_node_id            : 5        (first node past the branch point at 4)
axon_nodes             : [5, 6, 7, 8]
dendrite_nodes         : [1, 2, 3, 4, 9]
segregation_index      : 0.878    (defined)
axon_output_fraction   : 0.964
contact 7 -> (n3, 12)  : axo_dendritic, weight 9
```

The SI of 0.878 says the sites separate strongly but not perfectly. The cut is a structural estimate. It does not show that the branch at node 9 carries no output, and it says nothing about transmitter sign or physiology.

## Step 4: Segmentation QC, proofreading triage, and the release gate

### 4a. Segmentation QC

The fixture is a deliberately small twelve-voxel patch with three ground-truth neurons. Neuron B is split across two predicted segments (201 and 202). Neuron C is merged into segment 202 with B's tail. Run `/conn-segqc`.

| Metric | Value | How to read it |
|---|---|---|
| VOI split | 0.333 bits | Ground truth divided among too many predictions |
| VOI merge | 0.459 bits | Predictions combining distinct ground-truth segments |
| Adapted Rand (SNEMI3D foreground) | precision 0.714, recall 0.833, F1 0.769, error 0.231 | Pair-counting agreement on the foreground |
| Expected run length (Funke ERL) | 111.1 nm of 900 nm | Average length of a correct run, with merges counted as zero |

The ERL is Σ(run length²) / total skeleton length. Here the clean neuron A contributes a 300 nm run, neuron B contributes 100 nm before its merge, and neuron C contributes zero: (300² + 100²) / 900 = 111.1 nm. Five skeleton edges touch a merged prediction, so the split at the B boundary is counted under the merge rule, and the tool reports zero split edges.

### 4b. Proofreading triage

`/conn-proofread` ranks the orphan fragments. The policy has three bands. At or above 120 synapses, a human must proofread the fragment, even if it is autoproof-ready. Between 40 and 119, autoproof handles ready fragments and queues the rest as candidates. Below 40, the fragment waits as a low-priority orphan.

| Fragment | Synapses | Classification | Estimated hours |
|---|---|---|---|
| …0101 | 412 | mandatory human proofread | 2.06 |
| …0105 | 240 | mandatory human proofread | 1.20 |
| …0102 | 188 | mandatory human proofread | 0.94 |
| …0103 | 131 | reviewed (already completed) | 0 |
| …0104 | 96 | autoproof candidate | 0.10 |
| …0106 | 55 | autoproof ready | 0.05 |
| …0107 | 22 | sub-threshold orphan | 0.25 |

Three mandatory items are pending. The `mandatory_pending_count` is the number to watch.

### 4c. Graph gate

`/conn-validate` on `data/circuit_graph.json` passes, with one warning. The C→C edge is an autapse, which the gate asks you to review rather than discard. The result also carries the three completeness fractions (0.93, 0.42, 0.40), the residual error (0.03), and the biology this graph does not represent: neuromodulation, receptor density, hormones, and electrical gap junctions.

Four short negative and positive cases follow in the prompts file. Each is a separate input:

| Input | Expected | Observed |
|---|---|---|
| Soma-to-soma contact | block | block: `soma_edge` |
| Electrical gap junction, graph not declared gap-capable (FIB-SEM) | block | block: `gap_junction_modality` |
| Same gap junction, serial-section modality that supports it (*C. elegans*-style) | pass | pass |
| `error_free_claim: true` | block | block: residual error must be disclosed |

### 4d. Receipt-backed release (needs a model)

Lifecycle transitions are agent actions, not slash commands. Run Section B1 of the prompts file in the same session as Section A, so the receipts already exist. Each transition checks stored receipts:

```text
SPECIMEN_INTAKE → SAMPLE_PREP → IMAGING_ACQUISITION → ALIGNMENT_STITCHING → SEGMENTATION
  → SYNAPSE_DETECTION → PROOFREADING → ANNOTATION_TYPING → CONNECTOME_RELEASE
```

The release reads only receipts bound to `synthetic-mini-cns@v1.0#mat-2026-11-02`. The results below come from the verified replay:

| Attempt | Result |
|---|---|
| Release with a graph receipt for v0.9 only | refused: `release requires a passing conn_validate_graph receipt bound to …v1.0` |
| Release after a v1.0 graph receipt is recorded | `CONNECTOME_RELEASE`, `released_materialization` set |
| Re-pin to v2.0 after release | refused: `cannot overwrite released dataset identity on downstream transitions` |
| Skip stages from a fresh session (`SPECIMEN_INTAKE` → `CONNECTOME_RELEASE`) | refused: `illegal transition` |

`IMAGING_ACQUISITION` also needs a passing resolution receipt, which Step 2 provides.

## Step 5: Circuit routing, effective connectivity, and transmitter honesty

**Max flow (`/conn-flow`).** Sensorimotor capacity from A to C in the pinned graph is 12.999 (about 13; the solver's discretization step is 0.0014). The minimum cut is {A, B}. The output carries its own caveat: "structural capacity ignores neurotransmitter sign, receptor subtypes, and physiology."

**Effective connectivity (Section B2, needs a model).** Direct fractions are shares of each target's incoming weight: A→B 1.00, A→C 0.385, B→C 0.615. The two-hop score for A→C is 0.784, which is a score and not a probability. The step-retry layers place A at 0, and B and C at 1. The output labels itself "structural multi-hop score … not physiological causality or synaptic efficacy."

**Transmitter assignment (`/conn-nt`).**

| Input | Result | Why |
|---|---|---|
| Acetylcholine, 80 presynapses, not molecularly verified | assigned | Above the 60-synapse neuron floor; still carries a sign caution |
| Serotonin, 80 presynapses, not molecularly verified | unclear | Serotonin requires independent molecular verification |
| Acetylcholine, 20 presynapses | unclear | Below the neuron floor of 60 |

A predicted transmitter does not establish circuit sign on its own, and every output carries that caution.

**Morphology match (`/conn-match`).** Connectivity cosine is 1.0 for two vectors that are proportional, even though one has double the counts. That is what "magnitude-blind" means. The dotprop score for two parallel ten-point tracks, offset by 1 µm, is 0.882 with k = 5 and σ = 2.

**Column modules (Section B3, needs a model).** The audit includes `col-01` (complete) and `col-02` (flagged imperfect: unclear and missing types). It excludes `edge-01` because edge and DRA units are not columns. Left and right inputs (412 and 398) differ by 3.5%, which the tool reports as symmetric.

## Step 6: Cross-specimen comparison

`/conn-compare` takes pinned dataset references, a named directional preset, and per-specimen observations. The steps are:

1. Hemispheres from the same animal collapse to one specimen (so a single animal gives `n = 1`).
2. The preset calibrates the first dataset toward the second. This example uses the built-in `male-cns_vs_flywire` preset, with a scale factor of 0.79.
3. Edges below their synapse floors are filtered as noise.
4. A count-scale effect floor (40% here) must be met.
5. A Welch test runs on the square-root scale, and Benjamini–Hochberg FDR controls the family of tested edges at 1%.

The four edges in the fixture give four different outcomes:

| Edge | Specimens (A / B) | Count-scale effect | q (BH) | Label |
|---|---|---|---|---|
| AOTU-A→AOTU-B | 2 / 2 | 17.5% | 0.088 | `no_detected_difference` |
| single-animal-pair | 1 / 1 | 141.7% | n/a | `descriptive_only` |
| AOTU-A→AOTU-D | 3 / 3 | 48.3% | 0.00011 | `candidate_dimorphic` |
| sparse-edge | 2 / 2 | 23.5% | n/a | `below_detection` (noise filtered) |

`no_detected_difference` means the edge did not clear the floor and the FDR threshold. It is not evidence that the two datasets are equivalent.

`candidate_dimorphic` needs two more inputs, verified sex metadata and bilateral consistency. Run the second line in the prompts file, which sets `sex_metadata_verified` to `false`. The same AOTU-A→AOTU-D numbers then return `supported_difference`. Both labels are candidates for human review, and both come from synthetic numbers chosen to exercise the gates.

To use your own calibration, name it under `dataset_pair_presets` in `.nospace/connectomics.json` and pass that name as `preset`. `synthetic-cns_a_to_b` in the sample shows the pattern.

## Step 7: Epistemic honesty, human tissue, and reproducible artifacts

### 7a. Functional claims (`/conn-claim`)

| Claim | Evidence | Result |
|---|---|---|
| Monosynaptic excitation confirmed by paired recording | connectome + activity (`physiology_supported`) | pass |
| Brain simulation, model score 0.65 against a 0.70 baseline | `brain_simulation` | **block**: must beat the activity baseline |
| Same claim, model score 0.78 | pinned connectome, baseline win, perturbation reference | pass |
| Therapeutic drug target, no label | clinical boundary | **block**, plus a triangulation warning |
| Same idea labelled `hypothesis_only` | structural hypothesis | warn only |
| Consciousness, no label | consciousness boundary | **block** |
| Consciousness, labelled `scientifically_unknown` | boundary stated | pass |

The clinical and consciousness boundaries are checked from the claim text as well as the flags, so an unlabelled sentence is caught too. Clinical decisions are deferred to the `precmed` domain.

The last slash command in the prompts file contains a placeholder donor name. The command is refused before it reaches any tool, with `privacy_violation`. Identifying text is screened on slash-command input, not only on tool arguments.

### 7b. Human-tissue ethics (Section B4, needs a model)

`conn_check_human_ethics` is an agent tool and has no slash command.

| Input | Result |
|---|---|
| Surgical resection with IRB, documented consent, de-identification, and pathology | pass |
| Consent not documented | block: `consent` |
| An identifier placed in `metadata` (placeholder value) | block: `patient_identifiers` (`mrn_pattern`) |

The identifier check reports the rule that matched, never the value. The `Homo sapiens` inputs are hypothetical. The synthetic specimen in Steps 4 and 5 is `drosophila`, so the release does not need an ethics receipt. A human case must record one before `SAMPLE_PREP` can advance.

### 7c. Pinned viewer state (`/conn-ng`)

`conn_build_neuroglancer_state` writes a Neuroglancer v2 state with pinned layers. Segment IDs stay as exact decimal strings. JSON numbers cannot hold every uint64 above 2^53 (9,007,199,254,740,992), so the segment `9007199254740993` would silently change as a number. The output keeps it exact, along with the maximum value `18446744073709551615`:

```json
"segments": ["9007199254740993", "900000000000000001", "900000000000000002", "18446744073709551615"]
```

The `layer_pins` record each source's version and SHA-256. The `state_document_hash` authenticates the viewer JSON. The tool is explicit about what it does not guarantee: the host must enforce the pinned `/<version>/<sha256>` paths.

### 7d. Provenance bundle (Section B5, needs a model)

`conn_export_provenance` returns a PII-scrubbed, allowlisted bundle, schema `connectomics-provenance/v2`. It carries the policy digest, the governance thresholds in force, and the lifecycle state, including the released materialization, transition history, gate receipts, and analysis receipts. Ask the agent to summarise it, and do not let it write the file unless you approve. The `.gitignore` already excludes `provenance*.json`.

## Step 8: TOKN ecosystem features

**Subagents.** The domain registers three specialists, each with its prompt resolved through the prompt registry: `proofreading-qc-auditor` (segmentation, provenance, release QC), `circuit-connectome-analyst` (directed circuits, morphology, comparison), and `epistemic-function-reviewer` (claims, simulation honesty, human-tissue review).

**Six hooks.** They fire only when connectomics mode is active, so they cannot leak into another domain.

| Hook | Phase | Fires on | Purpose |
|---|---|---|---|
| Version-pin guard | before | lifecycle advance, compare, max flow, effective connectivity | Requires an immutable dataset pin |
| Human-tissue and PII guard | before | every `conn_*` tool | Requires a case-bound ethics receipt for human tissue; screens identifiers |
| Functional-claim guard | before | claim audit, lifecycle advance | Enforces triangulation and simulation-baseline rules |
| Comparative guard | before | compare | Enforces normalisation and FDR policy |
| Completeness disclosure | after | graph validation, max flow, effective connectivity, compare | Attaches completeness and unrepresented-biology fields |
| Transmitter caution | after | consensus transmitter | Attaches sign and co-transmission caveats |

**Fourteen slash commands.** `/conn-status`, `/conn-plan`, `/conn-resolution`, `/conn-swc`, `/conn-polarity`, `/conn-validate`, `/conn-segqc`, `/conn-proofread`, `/conn-nt`, `/conn-flow`, `/conn-compare`, `/conn-match`, `/conn-claim`, `/conn-ng`. The other tools are reached through the agent: effective connectivity, column modules, human ethics, lifecycle, and provenance.

**Cross-domain transfer.** Six structural-graph and epistemic-honesty techniques from this domain are registered in the `xfer` catalog for reuse by enterprise domains. Read `/learn xfer` for the pattern.

**Air-gap.** With Ollama or llama.cpp, add `--air-gap`. Web fetch, the browser, skill fetch, and telemetry are then disabled.

**Review and checkpoints.** `/review` reviews session changes (`summary`, `diff`, `files`, `checklist`). `/checkpoint save <description>` saves the conversation, and `/checkpoint <id>` restores it later.

## Cleanup

```powershell
Set-Location $HOME
Remove-Item -Recurse -Force $HOME\connectomics-run
```

```bash
cd "$HOME"
rm -rf -- ~/connectomics-run
```

## Reflect

- Which gate outcome surprised you most, and which number in the comparison table was easiest to misread?
- Edit `model_score` in the simulation claim to 0.70 (equal to the baseline) and predict the result before rerunning. Did the gate agree with your reasoning?
- Which results came from a tool, and which came from the model's prose? Which would you show an auditor?

## Troubleshooting

| Symptom | Fix |
|---|---|
| `--mode connectomics` refuses to start | Run `tokn license trial`, then `tokn license features`. |
| `domains:connectomics` is missing | The trial has ended or was never started. The community tier does not include domain modes. |
| `/conn-*` says it expects a JSON object | Keep each payload on one line with straight double quotes. Do not break the JSON across lines. |
| `tool … is not active` | Start the session with `--mode connectomics`. |
| `/conn-claim` refused with `privacy_violation` | Remove the identifying text. The screen is working as intended. |
| `unknown field` on load | `.nospace/connectomics.json` is strictly decoded. Remove unknown keys and check the file sits in `.nospace/`. |
| Release refused: no passing graph receipt | Run `/conn-validate` with the same `dataset_ref` (version and materialization) as the release. |
| `IMAGING_ACQUISITION` refused | Run `/conn-resolution` for a passing modality first. |
| `illegal transition` | Stages form a DAG. Check `/conn-status` and advance one stage at a time. |
| "Model provider not configured" | Expected for `/conn-*` only. Natural-language prompts need a provider (Step 1b). |
| Ollama or llama.cpp connection refused | Start `ollama serve` or `llama-server`, then check `OLLAMA_BASE_URL` or `GGUF_SERVER_URL` and rerun `tokn doctor`. |
