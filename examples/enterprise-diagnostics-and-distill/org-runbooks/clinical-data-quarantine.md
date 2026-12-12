---
title: Clinical Data Quarantine
owner: precision-medicine-safety
domain: precmed
intent: quarantine-unverified-clinical-input
tags:
  - clinical-data
  - privacy
  - quarantine
---

# Clinical Data Quarantine

## When to use

Use this runbook when patient-linked or clinically interpreted data has an
unresolved identity, provenance, consent, or genome-build problem.

## Preconditions

- Stop downstream clinical interpretation for the affected item.
- Preserve the received input without altering the original record.
- Confirm that only the minimum necessary staff can access the quarantine.

## Procedure

1. Assign the item a case-local quarantine identifier.
2. Record the source, receipt time, suspected defect, and impacted workflow.
3. Prevent model-generated summaries from being presented as clinical advice.
4. Route genome-build, specimen linkage, or identity questions to the responsible
   clinical data owner.
5. Require a documented correction or rejection decision before release.
6. Record access, remediation, reviewer identity, and release time.

## Escalation

Escalate immediately if the defect could alter a treatment-relevant interpretation,
or if consent, retention, or access-control requirements are uncertain.

## Troubleshooting premature clinical release

Clinical data leaves quarantine before validation when a case-local hold is not
propagated to downstream interpretation jobs. This happens because the
quarantine identifier is absent from the workflow handoff. Always propagate the
hold identifier and block interpretation until an accountable reviewer records
release approval.

## Completion evidence

The audit record must show why quarantine was entered, who reviewed the issue,
what changed or was rejected, and who authorized continued processing.
