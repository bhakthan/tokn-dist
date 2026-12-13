# Live `tokn agent-run` prompts

Optional live exercises. They need a TOKN trial or licence (`tokn license trial`
for a 14-day trial) plus a model provider, and each one may incur provider charges.
Domain modes are licence-gated, so run them only after the offline verifier passes.

Run each block from `examples/scientific-local-compute-uplift` with the `--mode`
flag on `agent-run`. Do not use the invalid global form `tokn --mode physai`.

Paste the text between the fences as the `--prompt` value, or save it to a file
and pass `--prompt-file`. Use `--max-steps 14` or higher for the multi-tool prompts.

Every prompt uses only the tools it names, edits no files, and reports the tool
receipts verbatim. Any refusal is a finding to report, not an error to work around.

---

## 1. quantumsci (`--mode quantumsci`)

```text
You are the Solstice Applied Research lab's quantum-chemistry reviewer. This is a
fictional organization and every fixture is synthetic. Do not estimate any energy
by hand. Use the compute_hamiltonian tool for every number.

1. For molecule H2 at bond_length_angstrom 0.735 with particle_number 2, call
   compute_hamiltonian three times, with mapping jordan_wigner, parity and
   bravyi_kitaev. Report total_ground_energy and exact_spectrum.ground_energy for each.
   State the largest absolute difference between the three mappings. Expected: at
   most 1e-10 Ha.
2. Call compute_hamiltonian for H2 at bond_length_angstrom 2.0 with mapping
   bravyi_kitaev and particle_number 2. Report total_ground_energy. Expected: greater
   than the 0.735 A value.
3. For HeH+ at bond_length_angstrom 0.7743 with mapping jordan_wigner, call
   compute_hamiltonian twice: once with basis_set sto-3g and once with basis_set
   sto-3g-szabo. Report both total_ground_energy values. Do not treat the two bases as
   interchangeable. Expected: sto-3g-szabo near -2.88071 Ha; sto-3g between -2.95 and
   -2.75 Ha.

Return a short table with one row per call: molecule, basis_set, mapping,
bond_length_angstrom, total_ground_energy, and any refusal reason. Do not edit files.
```

## 2. physai (`--mode physai`)

```text
You are the Solstice robotics and controls reviewer for a fictional warehouse cell.
The cell is synthetic, and this is a simulation and engineering pre-audit only. It
certifies nothing and it has no hardware. Read data/physai-workcell-spec.json and
data/physai-demos.json, then use the physai tools in this order:

1. build_sim_scene with the spec's scene block (robot franka_panda, two obstacles).
   Report valid_xml and dof.
2. domain_randomize with scenario bin_pick, num_variants 4 and seed 99. Call it a
   second time with the same inputs and confirm the variants are identical.
3. sim_env with the spec's sim_env block. Report numerically_stable.
4. plan_collision_free_path with the spec's planner_query. Report collision_free,
   path_length_m, and whether the straight line was rejected.
5. generate_grasp_candidates with the eight corner points and max_gripper_width_m
   0.085. Report num_candidates.
6. process_demonstrations and train_policy on the episodes in data/physai-demos.json,
   with ridge_lambda 0.000001. Report valid_episodes, total_steps, val_r2 and val_mse.
7. evaluate_policy_sim with the trained checkpoint and the two closed-loop scenarios
   from the spec. Report success_rate and hardware_ready.
8. dynamics_model on the dynamics_transitions list with ridge_lambda 0.00000001.
   Report one_step_r2 and contractive_stability.
9. submit_safety_audit with the spec's safety_audit block, then with
   negative_safety_audit. Report within_iso_15066_limits, physical_certification,
   and prohibited_contact_region for each.
10. start_ros2_nodes with preflight_only true. Report hardware_started.
11. Ask a file-reading physai tool to load ../outside.json. Report the refusal exactly.

Return one row per step with the receipt values. Do not edit files and do not
claim physical certification or hardware readiness.
```

## 3. drugdisc (`--mode drugdisc`)

```text
You are the Solstice medicinal-chemistry reviewer. The kinase target KIN-7 and the
compounds L07 and L11 are fictional. Read data/kinase-fep-work.json. Use the fep_run
tool for every number and do not compute any free energy by hand. Do not set
DRUGDISC_FEP_DRIVER; the work-sample and replica modes need no driver.

For each case in the file, call fep_run with its input fields and temperature_k
298.15, and report: ddg_kcalmol, ddg_forward_zwanzig_kcalmol,
ddg_reverse_zwanzig_kcalmol, hysteresis_kcalmol, sem_kcalmol, overlap_sufficient,
uncertainty, and ci95_half_width_kcalmol where present.

Then answer two questions in plain language:
- Can the constant-work case be reported as overlap-qualified? Explain why or why not.
- Should the saturated case (500 kcal/mol) be reported as a free energy? Explain.

Return a table with one row per case. Do not edit files and do not make any claim
about a real target, compound, or assay.
```

## 4. atmchem (`--mode atmchem`)

```text
You are the Solstice air-quality modeler. The sites, data, and organization are
synthetic. This is screening only and it is not a regulatory attainment
determination. Use the compute_rrf_attainment and run_cmaq tools and do not compute
any ratio by hand.

1. compute_rrf_attainment with base_case data/atmchem-o3-base.csv, future_case
   data/atmchem-o3-future.csv, species O3, method epa_top_days, top_days 10,
   min_base_threshold 60, min_days 5, and design_value 70.0 (ppb). Report rrf,
   future_dv, n_pairs, per-site RRF if present, and regulatory_authorized.
   Expected: rrf 0.5, future_dv 35.0, n_pairs 20, regulatory_authorized false.
2. compute_rrf_attainment with base_case data/atmchem-pm25-base.csv, future_case
   data/atmchem-pm25-future.csv, species PM2.5, method epa_top_days, top_fraction
   0.2, and design_value 35.0 (ug/m3). Report rrf, future_dv and n_pairs.
   Expected: rrf 0.9, future_dv 31.5, n_pairs 8.
3. run_cmaq with mode box_screen, mechanism CB6R5, domain synthetic-box-01,
   start_date 2026-06-01, end_date 2026-06-02, wind_speed_mps 2.0, box_length_km
   10, duration_hours 24, dt_hours 1, initial_ppb 40, emissions_ppb_hr 5 and
   loss_rate_per_hr 0.05. Report the final concentration. Say that box_screen is 0D
   screening and not a 3D CTM simulation.
4. compute_rrf_attainment with base_case ../outside.csv. Report the refusal exactly.

Do not edit files. Do not state that any result is a regulatory attainment
determination.
```

## 5. batterypass (`--mode batterypass`)

```text
You are the Solstice EU battery-passport platform engineer. The registry and
manufacturer are fictional. Use the batterypass tools.

1. Create the directory work/battery-ts with the shell tool (bp_generate_to_disk
   requires that the output directory already exists).
2. Call bp_generate_to_disk with kind service_scaffold, out_dir work/battery-ts,
   upstream set to the full text of data/battery-passport-openapi.json, and options
   {"language": "ts", "ModulePath": "solstice-battery-passport"}.
3. Report ok, kind, the files list, and the directory.
4. Read the generated TypeScript and state how a request to GET /passports/summary is
   routed relative to GET /passports/{id}. Quote the routing lines you rely on.
5. Confirm that the generated files are not hand-edited.

Do not edit the generated files. Do not claim that the output is a conformant or
certified passport implementation.
```
