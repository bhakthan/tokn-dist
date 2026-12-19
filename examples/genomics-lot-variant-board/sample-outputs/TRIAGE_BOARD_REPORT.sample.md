# COHORT-SYN-2026 | Fictional research methods board

Which claims follow from six records in demo-input/cohort_variants.json and board_memo.txt? Independent bounds and syntax checks → local metadata comparison; memo scope → reductions → replay and tamper control. Induction is exploratory. No biological samples or clinical conclusions.

Observed genomic_coord_ops and 18 gene queries, local_reference_index version 1, 2026-12-19. CV = mock assertion or note, OM = gene metadata only, AF = Tier 2 synthetic fraction (NA unknown, not zero; no AC/AN). GRCh38 patch and indexing unspecified. Bounds and parsing cannot establish allele identity or transcript mapping.

Sample | GRCh38 bounds | Raw notation / parsed | ClinVar / OMIM / gnomAD | Frame goals and limits
---|---|---|---|---
SYN-G01 MYBPC3 | chr11:47342758 true | `NM_000256.3:c.1504C>T` true | SYN-CV-01 / SYN-OM-01 / SYN-AF-01 | Tier 1 three-star, AF 0.00001; 02 eligible_syn_g01 and unfolded_signout proved; 03 opaque_signout not established; 04 total_cost and net_depth illustration
SYN-G02 TNNT2 | chr1:201364345 true | `NM_001001430.3:c.304C>T` true | SYN-CV-02 / SYN-OM-02 / SYN-AF-02 | Review pending; AF 0.082; 02 excluded_syn_g02 proved only for tag
SYN-G03 BRCA1 | chr17:43057051 true | `c.5266dupC` false | SYN-CV-03 / SYN-OM-03 / SYN-AF-03 | No variant match, AF NA; no goal. Hold for clarification of missing `NM_007294.4:`; not repaired
SYN-G04 LMNA | chr1:156134901 true | `NM_170707.4:c.1130G>A` true | SYN-CV-04 / SYN-OM-04 / SYN-AF-04 | VUS, AF NA; 03 fallacy_syn_g04 refuted
SYN-G05 MYH7 | chr14:23428993 true | `NM_000257.4:c.1208G>A` true | SYN-CV-05 / SYN-OM-05 / SYN-AF-05 | Placeholder without curated assertion, AF NA; 03 epistemic_floor_syn_g05 unknown
SYN-G06 SCN5A | chr3:38554055 true | `NM_000335.5:c.4868G>A` true | SYN-CV-06 / SYN-OM-06 / SYN-AF-06 | Unclassified, AF NA; 01 memo_release unknown

## Scope and inference

**01 unknown.** SYN-G06: “not all panel exons reached minimum depth and the cohort report is releasable”. Abstract exit 1, nl-001 blocking span `not all`: negation could cover depth alone or the conjunction. `abstain` leaves `scope_ambiguity` open. Research-only consent independently precludes clinical return.

**02 proved.** The bounded universal expands to two implications for SYN_G01 and SYN_G02 only. AND_ELIM selects the first; AND_INTRO joins syntax, consent and depth; MODUS_PONENS gives eligibility. Explicit unfolding of `ClinicalSignOutReady` joins syntax, consent and Tier-1 curation instead of depth. This is only a formula. Synthetic BA1: 0.082 > 0.05 establishes HighPopAF(SYN_G02). Assuming its tag would imply the opposite, yielding a contradiction. Constructive MODUS_TOLLENS excludes only `PathogenicTier1(SYN_G02)`, not risk or eligibility.

**03 refuted overall.** Countermodel: `"NeedsFunctionalAssay(SYN_G04)": true`, `"InSilicoDamaging(SYN_G04)": false`. The forward implication holds but a request cannot establish a prediction or assay result. VUS unchanged. Unlike 02, the opaque readiness atom can be false with all components true. Tier 4 SYN_G05 prediction INF, k=20 fails verified OBS, k≥28 by class and eight points. `toknish.evidence.class_below_floor` at `goals[2]`: `premise:prediction_syn_g05 lacks verified evidence at the required class`. Holes: `epistemic_floor_syn_g05:premise:prediction_syn_g05:toknish.evidence.class_below_floor` and `epistemic_floor_syn_g05:premise:prediction_syn_g05:toknish.evidence.k_below_floor`.

**04 proved.** Fourier–Motzkin AFFINE_REPLAY: WGS + Sanger + analysis ≤ 1200 + 300 + 200 = 1700 USD; raw ≥60× plus negative loss ≥−15× gives net ≥45×. Separately SYN-G01: 1150 + 280 + 180 = 1610 USD (90 USD under; component margins 50, 20, 20 USD); 68× − 12× = 56× (11× above; raw and loss margins 8× and 3×).

**05 vacuous.** Protocol-only unsupported_depth: ≥60× and ≤40× have no common model. INCONSISTENT_PREMISES supplies no proof of ≥100×.

## Induction

List: prepend last, `f(l) = [l[-1]] + l`, AST 2, training 3/3, holdout 1/1; six consistent candidates. Record QC exit 1: both cost 4 and fit 6/6 without holdout. At `depth_x=60 mq=50 vaf_bps=2499`, `depth_x >= 60 and mq >= 50` predicts true; `depth_x >= 60 and vaf_bps >= 2500` predicts false. Please supply the missing Boolean label; neither selected.

## Offline audit

One offline run. All reductions verified internally, including refusals 01, 03 and 05 (exit 1); only 02 and 04 proved and separately replayed true (exit 0). Valid JSON copy of 02 with changed overall verdict: verify-tampered.json false, exit 1, `toknish.proof.invalid_cert`: “overall verdict differs from goals”. Replay mismatch, not parse failure. Fixture receipt hashes bind synthetic declarations, not biological truth or fresh tool observations. No live explanation used; any such explanation is unverified. Normalization, reference concordance and callability unassessed. Open methods questions for fixture curator: identifier and scope; QC reviewer: probe label.

## Axiom Ledgers

IDs below correspond in order to the exact formulas left of ⊢ (verified first, then assumed). Every verified fact is trusted OBS k=30 with linked fixture receipt shown; assumptions untrusted without receipt or class/k unless specified. Statements are sequents under test, not verdicts.

```text
01
verified_facts []
assumed_axioms [consent_syn_g06]
classical_axioms []
unfolded_definitions []
open_holes [scope_ambiguity]
standalone_statement ResearchOnly(SYN_G06) ⊢ CohortReportReleasable

02
verified_facts [hgvs_syn_g01 sha256:31c7199de09b0644, consent_syn_g01 sha256:368515527291b73b, curated_syn_g01 sha256:af8913d89d988c9b, depth_syn_g01 sha256:eed0f777aa98b563, triage_rule sha256:561f2e44948f3706, exclusion_rule sha256:eea13a3d806efad4, high_af_syn_g02 sha256:45c3886725847866]
assumed_axioms []
classical_axioms []
unfolded_definitions [ClinicalSignOutReady]
open_holes []
standalone_statement HGVSValid(SYN_G01), ConsentClinical(SYN_G01), Tier1Curated(SYN_G01), DepthOK(SYN_G01), forall s in ClinicalPanel: HGVSValid(s) and ConsentClinical(s) and DepthOK(s) -> EligibleTriage(s), PathogenicTier1(SYN_G02) -> not HighPopAF(SYN_G02), HighPopAF(SYN_G02) ⊢ EligibleTriage(SYN_G01), not PathogenicTier1(SYN_G02), ClinicalSignOutReady

03
verified_facts [hgvs_syn_g01 sha256:31c7199de09b0644, consent_syn_g01 sha256:368515527291b73b, curated_syn_g01 sha256:af8913d89d988c9b, assay_rule sha256:0b852980a41d29e4, request_syn_g04 sha256:218dee3d5b057c54]
assumed_axioms [prediction_syn_g05 INF k=20]
classical_axioms []
unfolded_definitions []
open_holes [epistemic_floor_syn_g05:premise:prediction_syn_g05:toknish.evidence.class_below_floor, epistemic_floor_syn_g05:premise:prediction_syn_g05:toknish.evidence.k_below_floor]
standalone_statement HGVSValid(SYN_G01), ConsentClinical(SYN_G01), Tier1Curated(SYN_G01), InSilicoDamaging(SYN_G04) -> NeedsFunctionalAssay(SYN_G04), NeedsFunctionalAssay(SYN_G04), InSilicoDamaging(SYN_G05) ⊢ InSilicoDamaging(SYN_G04), ClinicalSignOutReady, InSilicoDamaging(SYN_G05)

04
verified_facts []
assumed_axioms [wgs_cap, sanger_cap, analysis_cap, depth_floor, duplicate_cap]
classical_axioms []
unfolded_definitions []
open_holes []
standalone_statement affine(1*wgs_usd <= 1200 in USD), affine(1*sanger_usd <= 300 in USD), affine(1*analysis_usd <= 200 in USD), affine(1*raw_depth_x >= 60 in x), affine(1*dup_loss_x <= 15 in x) ⊢ affine(1*analysis_usd + 1*sanger_usd + 1*wgs_usd <= 1700 in USD), affine(-1*dup_loss_x + 1*raw_depth_x >= 45 in x)

05
verified_facts []
assumed_axioms [minimum, maximum]
classical_axioms []
unfolded_definitions []
open_holes []
standalone_statement affine(1*raw_depth_x >= 60 in x), affine(1*raw_depth_x <= 40 in x) ⊢ affine(1*raw_depth_x >= 100 in x)
```

## Canonical contracts and certificates

```text
outputs/02.tokn | verify-02.json true
frame sha256:9af74d0b9aa385e4470cb724feb8fc9627501256b917fb94627eedaeeb918597
toknish-proof-v1 root sha256:039812b59a552611e0f3aebcd6cede36e355eb246294d3e263834e1e89d7b3b7
contract sha256:6a2dce0adfaa415c26ed0067ec0831dd9d93914a6cb68391c70e012f04bc86f0
inputs bool: all symbols in requires plus ClinicalSignOutReady
requires HGVSValid_SYN_G01 and ConsentClinical_SYN_G01 and Tier1Curated_SYN_G01 and DepthOK_SYN_G01 and (not (HGVSValid_SYN_G01 and ConsentClinical_SYN_G01 and DepthOK_SYN_G01) or EligibleTriage_SYN_G01) and (not (HGVSValid_SYN_G02 and ConsentClinical_SYN_G02 and DepthOK_SYN_G02) or EligibleTriage_SYN_G02) and (not PathogenicTier1_SYN_G02 or not HighPopAF_SYN_G02) and HighPopAF_SYN_G02
ensures checked EligibleTriage_SYN_G01 and not PathogenicTier1_SYN_G02 and HGVSValid_SYN_G01 and ConsentClinical_SYN_G01 and Tier1Curated_SYN_G01
on_unknown hold

outputs/04.tokn | verify-04.json true
frame sha256:4cbb8f797cf99f0451766e7ccba5a7e938b84d5e926aa5f5a801d098767fa85c
toknish-proof-v1 root sha256:6ba9f78ce2d448f5d699bede798cef13dcb1ad052f8b884c7d5d4b9587a04c73
contract sha256:579bda034acde52dd58a56f4d2bf3d94e484a763222ac95a97ec19f8d7e2c22d
integer inputs: wgs_usd, sanger_usd, analysis_usd (USD); raw_depth_x, dup_loss_x (x)
requires wgs_usd <= 1200 in USD and sanger_usd <= 300 in USD and analysis_usd <= 200 in USD and raw_depth_x >= 60 in x and dup_loss_x <= 15 in x
ensures checked analysis_usd + sanger_usd + wgs_usd <= 1700 in USD and -1 * dup_loss_x + raw_depth_x >= 45 in x
on_unknown hold
```
