# Connectomics walkthrough prompts

Copy-paste prompts for the [README](../README.md). There are two sections.

- **Section A: slash commands.** Every line that starts with `/conn-` calls a connectomics tool directly. No model is needed. Paste them in order into one session: `tokn agent-repl --mode connectomics --repo-root . --permission-mode default`. Keep that session open, because the case state (lifecycle stage, pinned dataset, gate receipts) lives in memory for the session.
- **Section B: agent prompts.** Plain-language instructions and the exact tool payloads for the model. These need a configured provider. Run them in the same session, after Section A.

Paste each `/conn-` line as a single line. The REPL splits input on whitespace and rejoins the JSON, so the payloads survive, but a line break inside the JSON would split the command.

## Section A: slash commands, in order

### Step 1: Orient

```text
/conn-status
```

### Step 2: Tissue consumption and modality

The first line is a negative check. Expected result: `block`, because a live functional perturbation after fatal EM needs a homologous specimen.

```text
/conn-resolution {"modality":"ss_tem","voxel_nm":[4,4,45],"destructive":true,"retains_sections":true,"plans_live_functional_perturbation":true}
```

Then compare the three acquisition routes. Expected: FIB-SEM blocks same-specimen re-imaging, multi-beam SEM warns, LICONN passes with a warning about fatal preparation.

```text
/conn-resolution {"modality":"fib_sem","voxel_nm":[8,8,8],"destructive":true,"consumes_specimen":true,"plans_same_specimen_reimaging":true}
/conn-resolution {"modality":"multibeam_sem","voxel_nm":[4,4,30],"destructive":true,"retains_sections":true,"plans_same_specimen_reimaging":true}
/conn-resolution {"modality":"liconn_optical","voxel_nm":[100,100,100],"voxel_frame":"expanded","requires_expansion":true,"expansion_factor":10,"expansion_uncertainty_pct":5,"consumes_specimen":true}
```

Planning budget for a 60 µm cube, one line per modality:

```text
/conn-plan {"volume_nm":[60000,60000,60000],"modality":"fib_sem"}
/conn-plan {"volume_nm":[60000,60000,60000],"modality":"multibeam_sem"}
/conn-plan {"volume_nm":[60000,60000,60000],"modality":"liconn_optical"}
```

### Step 3: Morphology and compartment polarity

```text
/conn-swc {"swc":"# Synthetic mini-connectome neuron. Illustrative geometry, not a reconstruction.\n# Columns: id type x y z radius parent\n# Coordinates are expanded-frame micrometres; physical = coordinate / expansion_factor (4.0 in this walkthrough).\n# Soma is multipoint (ids 1 and 2 both type 1): one biological soma.\n# Neurite type is left generic (3) on purpose: compartment polarity comes from synapse flow, not from the label.\n1 1 0.0 0.0 0.0 6.0 -1  # soma sample 1 (root)\n2 1 8.0 0.0 0.0 6.0 1   # soma sample 2\n3 3 24.0 0.0 0.0 1.5 2\n4 3 48.0 6.0 0.0 1.4 3  # branch point\n5 3 72.0 12.0 0.0 1.3 4\n6 3 96.0 12.0 0.0 1.2 5 # bifurcation: children 7 and 8\n7 3 120.0 24.0 0.0 1.1 6 # distal terminal (about 6.7 um physical, kept)\n8 3 100.0 -2.0 0.0 0.9 6 # short terminal twig (about 3.6 um physical, pruned)\n9 3 72.0 -18.0 0.0 1.2 4 # second terminal branch (about 8.5 um physical, kept)\n","expansion_factor":4.0}
/conn-polarity {"neuron_id":"900000000000000001","nodes":[{"id":1,"type":1,"x":0.0,"y":0.0,"z":0.0,"radius":1.5,"parent":-1},{"id":2,"type":1,"x":2.0,"y":0.0,"z":0.0,"radius":1.5,"parent":1},{"id":3,"type":3,"x":6.0,"y":0.0,"z":0.0,"radius":0.375,"parent":2},{"id":4,"type":3,"x":12.0,"y":1.5,"z":0.0,"radius":0.35,"parent":3},{"id":5,"type":3,"x":18.0,"y":3.0,"z":0.0,"radius":0.325,"parent":4},{"id":6,"type":3,"x":24.0,"y":3.0,"z":0.0,"radius":0.3,"parent":5},{"id":7,"type":3,"x":30.0,"y":6.0,"z":0.0,"radius":0.275,"parent":6},{"id":8,"type":3,"x":25.0,"y":-0.5,"z":0.0,"radius":0.225,"parent":6},{"id":9,"type":3,"x":18.0,"y":-4.5,"z":0.0,"radius":0.3,"parent":4}],"synapses":[{"node_id":1,"input_count":1},{"node_id":3,"input_count":2},{"node_id":4,"input_count":1},{"node_id":5,"output_count":4},{"node_id":6,"output_count":6},{"node_id":7,"output_count":9},{"node_id":8,"output_count":8},{"node_id":9,"input_count":17,"output_count":1}],"contacts":[{"id":"c-01","pre_neuron_id":"900000000000000001","pre_node_id":7,"post_neuron_id":"900000000000000003","post_node_id":12,"weight":9}],"partner_compartments":{"900000000000000003":{"12":"dendrite"}}}
```

### Step 4: Segmentation QC, proofreading, and graph gate

```text
/conn-segqc {"dataset_ref":{"id":"synthetic-mini-cns","version":"v1.0","materialization":"mat-2026-11-02","sha256":"9401113eebceb094acc6502973c421b2d0c5df8a67414c0d5d3e33c715893aa9"},"gt_labels":[1,1,1,1,2,2,2,2,3,3,3,3],"pred_labels":[101,101,101,101,201,201,202,202,202,202,202,202],"skeleton_edges":[{"skeleton_id":"skel-A","u":1,"v":2,"length_nm":100},{"skeleton_id":"skel-A","u":2,"v":3,"length_nm":100},{"skeleton_id":"skel-A","u":3,"v":4,"length_nm":100},{"skeleton_id":"skel-B","u":5,"v":6,"length_nm":100},{"skeleton_id":"skel-B","u":6,"v":7,"length_nm":100},{"skeleton_id":"skel-B","u":7,"v":8,"length_nm":100},{"skeleton_id":"skel-C","u":9,"v":10,"length_nm":100},{"skeleton_id":"skel-C","u":10,"v":11,"length_nm":100},{"skeleton_id":"skel-C","u":11,"v":12,"length_nm":100}],"node_predictions":{"1":101,"2":101,"3":101,"4":101,"5":201,"6":201,"7":202,"8":202,"9":202,"10":202,"11":202,"12":202}}
/conn-proofread {"dataset_ref":{"id":"synthetic-mini-cns","version":"v1.0","materialization":"mat-2026-11-02","sha256":"9401113eebceb094acc6502973c421b2d0c5df8a67414c0d5d3e33c715893aa9"},"fragments":[{"id":"900000000000000101","synaptic_degree":412,"downstream_reach":36,"autoproof_ready":true,"reviewed":false},{"id":"900000000000000102","synaptic_degree":188,"downstream_reach":9,"autoproof_ready":false,"reviewed":false},{"id":"900000000000000103","synaptic_degree":131,"downstream_reach":22,"autoproof_ready":false,"reviewed":true},{"id":"900000000000000104","synaptic_degree":96,"downstream_reach":4,"autoproof_ready":false,"reviewed":false},{"id":"900000000000000105","synaptic_degree":240,"downstream_reach":15,"autoproof_ready":true,"reviewed":false},{"id":"900000000000000106","synaptic_degree":55,"downstream_reach":2,"autoproof_ready":true,"reviewed":false},{"id":"900000000000000107","synaptic_degree":22,"downstream_reach":1,"autoproof_ready":false,"reviewed":false}],"min_synapses":120,"autoproof_min":40}
/conn-validate {"dataset_ref":{"id":"synthetic-mini-cns","version":"v1.0","materialization":"mat-2026-11-02","sha256":"9401113eebceb094acc6502973c421b2d0c5df8a67414c0d5d3e33c715893aa9"},"nodes":[{"id":"900000000000000001","soma_count":1},{"id":"900000000000000002","soma_count":1},{"id":"900000000000000003","soma_count":1},{"id":"900000000000000004","soma_count":0,"orphan_fragment":true}],"edges":[{"pre":"900000000000000001","post":"900000000000000002","polarity":"pre_to_post","pre_compartment":"axon","post_compartment":"dendrite","weight_proxy":"synapse_count"},{"pre":"900000000000000001","post":"900000000000000003","polarity":"pre_to_post","pre_compartment":"axon","post_compartment":"dendrite","weight_proxy":"synapse_count"},{"pre":"900000000000000002","post":"900000000000000003","polarity":"pre_to_post","pre_compartment":"axon","post_compartment":"dendrite","weight_proxy":"synapse_count"},{"pre":"900000000000000003","post":"900000000000000003","polarity":"pre_to_post","pre_compartment":"axon","post_compartment":"dendrite","weight_proxy":"synapse_count"},{"pre":"900000000000000001","post":"900000000000000004","polarity":"pre_to_post","pre_compartment":"axon","post_compartment":"unassigned","weight_proxy":"synapse_count"}],"presyn_completeness":0.93,"postsyn_completeness":0.42,"connection_completeness":0.4,"residual_error_estimate":0.03,"modality_supports_gap_junctions":false}
```

Gate demonstrations. Each line is a separate input. Expected: the soma-to-soma contact and the unsupported gap junction block, the supported ssTEM gap junction passes, and `error_free_claim` blocks.

```text
/conn-validate {"nodes":[{"id":"ce-syn-01","soma_count":1},{"id":"ce-syn-02","soma_count":1}],"edges":[{"pre":"ce-syn-01","post":"ce-syn-02","polarity":"pre_to_post","pre_compartment":"soma","post_compartment":"soma","weight_proxy":"synapse_count"}],"presyn_completeness":0.93,"postsyn_completeness":0.42,"connection_completeness":0.4,"residual_error_estimate":0.03}
/conn-validate {"nodes":[{"id":"ce-syn-01","soma_count":1},{"id":"ce-syn-02","soma_count":1}],"edges":[{"pre":"ce-syn-01","post":"ce-syn-02","edge_type":"electrical_gap_junction","polarity":"bidirectional","weight_proxy":"gap_junction_count"}],"presyn_completeness":0.93,"postsyn_completeness":0.42,"connection_completeness":0.4,"residual_error_estimate":0.03}
/conn-validate {"nodes":[{"id":"ce-syn-01","soma_count":1},{"id":"ce-syn-02","soma_count":1}],"edges":[{"pre":"ce-syn-01","post":"ce-syn-02","edge_type":"electrical_gap_junction","polarity":"bidirectional","weight_proxy":"gap_junction_count"}],"presyn_completeness":0.93,"postsyn_completeness":0.42,"connection_completeness":0.4,"residual_error_estimate":0.03,"modality_supports_gap_junctions":true}
/conn-validate {"nodes":[{"id":"n1","soma_count":1},{"id":"n2","soma_count":1}],"edges":[{"pre":"n1","post":"n2","polarity":"pre_to_post","weight_proxy":"synapse_count"}],"presyn_completeness":0.93,"postsyn_completeness":0.42,"connection_completeness":0.4,"residual_error_estimate":0.03,"error_free_claim":true}
```

### Step 5: Circuit routing and transmitter honesty

```text
/conn-flow {"dataset_ref":{"id":"synthetic-mini-cns","version":"v1.0","materialization":"mat-2026-11-02","sha256":"9401113eebceb094acc6502973c421b2d0c5df8a67414c0d5d3e33c715893aa9"},"edges":[{"from":"900000000000000001","to":"900000000000000002","weight":14},{"from":"900000000000000001","to":"900000000000000003","weight":5},{"from":"900000000000000002","to":"900000000000000003","weight":8}],"sources":["900000000000000001"],"sinks":["900000000000000003"]}
/conn-nt {"scope":"neuron","neuron_presynapses":80,"confidence":0.9,"prediction":"acetylcholine","molecularly_verified":false}
/conn-nt {"scope":"neuron","neuron_presynapses":80,"confidence":0.9,"prediction":"serotonin","molecularly_verified":false}
/conn-match {"vector_a":{"TYPE-A":3,"TYPE-B":1,"TYPE-C":5},"vector_b":{"TYPE-A":6,"TYPE-B":2,"TYPE-C":10}}
/conn-match {"points_a":[[0,0,0],[1,0,0],[2,0.1,0],[3,0,0],[4,0.05,0],[5,0,0],[6,0,0],[7,0,0],[8,0,0],[9,0,0]],"points_b":[[0,0,1],[1,0,1],[2,0.1,1],[3,0,1],[4,0.05,1],[5,0,1],[6,0,1],[7,0,1],[8,0,1],[9,0,1]],"k":5,"sigma":2}
```

### Step 6: Cross-specimen comparison

Expected: four edges, four different outcomes. The main run uses the built-in `male-cns_vs_flywire` preset with sex metadata verified. The second run changes only `sex_metadata_verified` to `false`.

```text
/conn-compare {"pairs":[{"edge_id":"AOTU-A->AOTU-B","observations_a":[{"specimen_id":"SPC-M01","hemisphere":"L","synapses":62},{"specimen_id":"SPC-M01","hemisphere":"R","synapses":58},{"specimen_id":"SPC-M02","hemisphere":"L","synapses":66},{"specimen_id":"SPC-M02","hemisphere":"R","synapses":60}],"observations_b":[{"specimen_id":"SPC-F01","hemisphere":"L","synapses":41},{"specimen_id":"SPC-F01","hemisphere":"R","synapses":44},{"specimen_id":"SPC-F02","hemisphere":"L","synapses":38},{"specimen_id":"SPC-F02","hemisphere":"R","synapses":40}],"bilateral_consistent":true},{"edge_id":"single-animal-pair","observations_a":[{"specimen_id":"SPC-M03","hemisphere":"L","synapses":120},{"specimen_id":"SPC-M03","hemisphere":"R","synapses":125}],"observations_b":[{"specimen_id":"SPC-F03","hemisphere":"L","synapses":15},{"specimen_id":"SPC-F03","hemisphere":"R","synapses":18}],"bilateral_consistent":true},{"edge_id":"AOTU-A->AOTU-D","observations_a":[{"specimen_id":"SPC-M04","hemisphere":"L","synapses":71},{"specimen_id":"SPC-M04","hemisphere":"R","synapses":69},{"specimen_id":"SPC-M05","hemisphere":"L","synapses":74},{"specimen_id":"SPC-M05","hemisphere":"R","synapses":72},{"specimen_id":"SPC-M06","hemisphere":"L","synapses":70},{"specimen_id":"SPC-M06","hemisphere":"R","synapses":73}],"observations_b":[{"specimen_id":"SPC-F04","hemisphere":"L","synapses":36},{"specimen_id":"SPC-F04","hemisphere":"R","synapses":34},{"specimen_id":"SPC-F05","hemisphere":"L","synapses":33},{"specimen_id":"SPC-F05","hemisphere":"R","synapses":35},{"specimen_id":"SPC-F06","hemisphere":"L","synapses":35},{"specimen_id":"SPC-F06","hemisphere":"R","synapses":34}],"bilateral_consistent":true},{"edge_id":"sparse-edge","observations_a":[{"specimen_id":"SPC-M01","synapses":3},{"specimen_id":"SPC-M02","synapses":2}],"observations_b":[{"specimen_id":"SPC-F01","synapses":4},{"specimen_id":"SPC-F02","synapses":1}]}],"options":{"dataset_a":{"id":"synthetic-male-cns","version":"v1.0"},"dataset_b":{"id":"synthetic-flywire-like","version":"v1.0"},"preset":"male-cns_vs_flywire","sex_metadata_verified":true,"bilateral_consistent":true}}
/conn-compare {"pairs":[{"edge_id":"AOTU-A->AOTU-B","observations_a":[{"specimen_id":"SPC-M01","hemisphere":"L","synapses":62},{"specimen_id":"SPC-M01","hemisphere":"R","synapses":58},{"specimen_id":"SPC-M02","hemisphere":"L","synapses":66},{"specimen_id":"SPC-M02","hemisphere":"R","synapses":60}],"observations_b":[{"specimen_id":"SPC-F01","hemisphere":"L","synapses":41},{"specimen_id":"SPC-F01","hemisphere":"R","synapses":44},{"specimen_id":"SPC-F02","hemisphere":"L","synapses":38},{"specimen_id":"SPC-F02","hemisphere":"R","synapses":40}],"bilateral_consistent":true},{"edge_id":"single-animal-pair","observations_a":[{"specimen_id":"SPC-M03","hemisphere":"L","synapses":120},{"specimen_id":"SPC-M03","hemisphere":"R","synapses":125}],"observations_b":[{"specimen_id":"SPC-F03","hemisphere":"L","synapses":15},{"specimen_id":"SPC-F03","hemisphere":"R","synapses":18}],"bilateral_consistent":true},{"edge_id":"AOTU-A->AOTU-D","observations_a":[{"specimen_id":"SPC-M04","hemisphere":"L","synapses":71},{"specimen_id":"SPC-M04","hemisphere":"R","synapses":69},{"specimen_id":"SPC-M05","hemisphere":"L","synapses":74},{"specimen_id":"SPC-M05","hemisphere":"R","synapses":72},{"specimen_id":"SPC-M06","hemisphere":"L","synapses":70},{"specimen_id":"SPC-M06","hemisphere":"R","synapses":73}],"observations_b":[{"specimen_id":"SPC-F04","hemisphere":"L","synapses":36},{"specimen_id":"SPC-F04","hemisphere":"R","synapses":34},{"specimen_id":"SPC-F05","hemisphere":"L","synapses":33},{"specimen_id":"SPC-F05","hemisphere":"R","synapses":35},{"specimen_id":"SPC-F06","hemisphere":"L","synapses":35},{"specimen_id":"SPC-F06","hemisphere":"R","synapses":34}],"bilateral_consistent":true},{"edge_id":"sparse-edge","observations_a":[{"specimen_id":"SPC-M01","synapses":3},{"specimen_id":"SPC-M02","synapses":2}],"observations_b":[{"specimen_id":"SPC-F01","synapses":4},{"specimen_id":"SPC-F02","synapses":1}]}],"options":{"dataset_a":{"id":"synthetic-male-cns","version":"v1.0"},"dataset_b":{"id":"synthetic-flywire-like","version":"v1.0"},"preset":"male-cns_vs_flywire","sex_metadata_verified":false,"bilateral_consistent":true}}
```

### Step 7: Functional claims and reproducible artifacts

Expected: the physiology claim passes; the simulation claim blocks at 0.65 against a 0.70 baseline and passes at 0.78; unlabelled clinical and consciousness claims block; labelled versions pass with the stated boundary. The last line shows the PII pre-screen.

```text
/conn-claim {"claim":"Monosynaptic excitation from class A to class B is confirmed by paired recording in a subset of specimens.","claim_class":"physiology_supported","claim_confirmed":true,"evidence_layers":["connectome","activity_or_physiology"]}
/conn-claim {"claim":"Simulating the mini-circuit reproduces held-out activity.","claim_label":"brain_simulation","evidence_layers":["connectome","activity_or_physiology","behavior"],"proofread_connectome":true,"connectome_ref":"synthetic-mini-cns@v1.0","beats_activity_baseline":true,"baseline_name":"activity-only-AR10","baseline_score":0.7,"perturbation_validated":true,"perturbation_ref":"ablation-exp-4","model_score":0.65}
/conn-claim {"claim":"Simulating the mini-circuit reproduces held-out activity.","claim_label":"brain_simulation","evidence_layers":["connectome","activity_or_physiology","behavior"],"proofread_connectome":true,"connectome_ref":"synthetic-mini-cns@v1.0","beats_activity_baseline":true,"baseline_name":"activity-only-AR10","baseline_score":0.7,"perturbation_validated":true,"perturbation_ref":"ablation-exp-4","model_score":0.78}
/conn-claim {"claim":"This wiring map can guide a therapeutic drug target for patients.","evidence_layers":["connectome"]}
/conn-claim {"claim":"This wiring map may suggest a drug-target hypothesis for later testing.","claim_label":"hypothesis_only","clinical_or_drug_target":true,"evidence_layers":["connectome"]}
/conn-claim {"claim":"Connectome wiring explains consciousness.","consciousness_claim":true,"evidence_layers":["connectome"]}
/conn-claim {"claim":"Whether this wiring map relates to conscious experience is scientifically unknown.","claim_label":"scientifically_unknown","consciousness_claim":true,"evidence_layers":["connectome"]}
/conn-claim {"claim":"Patient Name: Example Donor. Tissue from the surgical case."}
```

Neuroglancer state, pinned and with segment IDs above 2^53:

```text
/conn-ng {"dataset_id":"synthetic-mini-cns","dataset_source_uri":"https://storage.example.org/synthetic-mini-cns/versions/v1.0/9401113eebceb094acc6502973c421b2d0c5df8a67414c0d5d3e33c715893aa9/segmentation","dataset_version":"v1.0","materialization_tag":"mat-2026-11-02","source_sha256":"9401113eebceb094acc6502973c421b2d0c5df8a67414c0d5d3e33c715893aa9","voxel_nm":[8,8,8],"position":[512,384,96],"dimensions":[1024,1024,256],"selected_segments":["900000000000000001","900000000000000002","9007199254740993","18446744073709551615"],"cut_point_annotations":[{"id":"cut-001","label":"proposed split (human review)","position":[512,384,96],"kind":"split_candidate"}],"additional_layers":[{"name":"em","type":"image","source_uri":"https://storage.example.org/synthetic-mini-cns/versions/v1.0/190595445fe0d0605426864e90388fa2c88175aecf14413076ce8e8a6f42d0cb/em","version":"v1.0","sha256":"190595445fe0d0605426864e90388fa2c88175aecf14413076ce8e8a6f42d0cb"}]}
```

## Section B: agent prompts (needs a model)

Paste each prompt into `tokn agent-repl --mode connectomics` after Section A. Use `--max-steps 40` or higher on `agent-run`, because the release gate is a multi-step sequence. Tool payloads are in fenced `json` blocks under the tool name.

### B1: Release gate through CONNECTOME_RELEASE

Ask the agent to call `conn_validate_resolution`, then walk the lifecycle with `conn_advance_lifecycle`, one stage per call, and stop at the first refused transition. The receipts from Section A are already in the session, so the release can pass. Expected: `CONNECTOME_RELEASE` with `released_materialization` set to `synthetic-mini-cns@v1.0#mat-2026-11-02:<digest>`.

Tool: `conn_advance_lifecycle` (first, to SAMPLE_PREP)

```json
{"to":"SAMPLE_PREP","species":"drosophila","specimen_id":"SYN-MINI-01"}
```

Tool: `conn_advance_lifecycle` (to IMAGING_ACQUISITION)

```json
{"to":"IMAGING_ACQUISITION","modality":"fib_sem"}
```

Tool: `conn_advance_lifecycle` (to ALIGNMENT_STITCHING)

```json
{"to":"ALIGNMENT_STITCHING"}
```

Tool: `conn_advance_lifecycle` (to SEGMENTATION)

```json
{"to":"SEGMENTATION"}
```

Tool: `conn_advance_lifecycle` (to SYNAPSE_DETECTION)

```json
{"to":"SYNAPSE_DETECTION"}
```

Tool: `conn_advance_lifecycle` (to PROOFREADING)

```json
{"to":"PROOFREADING"}
```

Tool: `conn_advance_lifecycle` (to ANNOTATION_TYPING)

```json
{"to":"ANNOTATION_TYPING"}
```

Tool: `conn_advance_lifecycle` (to CONNECTOME_RELEASE, pinned)

```json
{"to":"CONNECTOME_RELEASE","dataset_ref":{"id":"synthetic-mini-cns","version":"v1.0","materialization":"mat-2026-11-02","sha256":"9401113eebceb094acc6502973c421b2d0c5df8a67414c0d5d3e33c715893aa9"}}
```

Tool: `conn_advance_lifecycle` (negative: skipping a stage must be refused; run in a fresh session)

```json
{"to":"CONNECTOME_RELEASE","dataset_ref":{"id":"synthetic-mini-cns","version":"v1.0","materialization":"mat-2026-11-02","sha256":"9401113eebceb094acc6502973c421b2d0c5df8a67414c0d5d3e33c715893aa9"}}
```

### B2: Effective connectivity

Tool: `conn_effective_connectivity`

```json
{"dataset_ref":{"id":"synthetic-mini-cns","version":"v1.0","materialization":"mat-2026-11-02","sha256":"9401113eebceb094acc6502973c421b2d0c5df8a67414c0d5d3e33c715893aa9"},"edges":[{"from":"900000000000000001","to":"900000000000000002","weight":14},{"from":"900000000000000001","to":"900000000000000003","weight":5},{"from":"900000000000000002","to":"900000000000000003","weight":8}],"sources":["900000000000000001"],"seed":7,"iterations":200}
```

### B3: Column module audit

Tool: `conn_evaluate_column_modules`

```json
{"modules":[{"id":"col-01","assigned_types":["TYPE-A","TYPE-B","TYPE-C","TYPE-D","TYPE-E"],"expected_type_set":["TYPE-A","TYPE-B","TYPE-C","TYPE-D","TYPE-E"],"expected_types":5,"anchor_count":3,"is_edge_or_dra":false,"unclear":false,"over_assigned":false},{"id":"col-02","assigned_types":["TYPE-A","TYPE-B"],"expected_type_set":["TYPE-A","TYPE-B","TYPE-C","TYPE-D","TYPE-E"],"expected_types":5,"anchor_count":3,"is_edge_or_dra":false,"unclear":true,"over_assigned":false},{"id":"edge-01","assigned_types":[],"is_edge_or_dra":true,"unclear":false,"over_assigned":false}],"target_anchor_count":3,"anchor_independent":true,"left_inputs":412,"right_inputs":398}
```

### B4: Human-tissue ethics and PII

Ask the agent to call `conn_check_human_ethics` three times, once per payload below, and to report only the gate status and the check name. Expected: the first passes, the second blocks on consent, and the third blocks on an identifier. The agent must not repeat the identifier in its answer.

Tool: `conn_check_human_ethics` (valid surgical resection)

```json
{"species":"Homo sapiens","human_tissue":true,"irb_approved":true,"consent_documented":true,"deidentified":true,"tissue_source":"surgical_resection","resection_pathology":"temporal_lobe_epilepsy","donor_context":"adult donor, de-identified case code HC-07"}
```

Tool: `conn_check_human_ethics` (consent missing)

```json
{"species":"Homo sapiens","irb_approved":true,"consent_documented":false,"deidentified":true,"tissue_source":"postmortem_reference"}
```

Tool: `conn_check_human_ethics` (identifier in metadata; placeholder value)

```json
{"species":"Homo sapiens","irb_approved":true,"consent_documented":true,"deidentified":true,"tissue_source":"postmortem_reference","metadata":{"note":"MRN: 0000001"}}
```

### B5: Provenance bundle

Tool: `conn_export_provenance`

```json
{}
```

Then ask: `Summarise the provenance bundle: schema, lifecycle state, number of gate receipts, and policy digest. Do not write it to a file unless I approve.`

## Optional: one guided model run

A single non-interactive run that performs Steps 2 to 4 and the release gate. It starts a new session, so it needs its own receipts. Use the same lines as B1, in one prompt:

```text
tokn agent-run --mode connectomics --repo-root . --permission-mode default --max-steps 60 --prompt "Using the connectomics tools and the files in data/, run the release gate for synthetic-mini-cns v1.0. First call conn_validate_resolution for fib_sem at 8 8 8 nm with same-specimen re-imaging planned. Then evaluate data/segmentation_eval.json, prioritise data/proofreading_queue.json, and validate data/circuit_graph.json. Then advance the lifecycle one stage at a time to CONNECTOME_RELEASE, pinned to dataset_ref id synthetic-mini-cns, version v1.0, materialization mat-2026-11-02. Report every tool status and quote any refused transition. Do not edit files."
```
