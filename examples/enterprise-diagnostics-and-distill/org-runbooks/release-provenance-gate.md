---
title: Release Provenance Gate
owner: ai-platform-governance
domain: cross-domain
intent: approve-regulated-release
tags:
  - provenance
  - release
  - supply-chain
---

# Release Provenance Gate

## When to use

Apply this gate before promoting an agent, policy bundle, model configuration, or
supporting toolchain into a regulated production environment.

## Preconditions

- The candidate artifact is immutable and has a stable digest.
- Source, build environment, tests, and approval records are available.
- The expected target environment and release channel are explicit.

## Procedure

1. Match the artifact digest to the approved build record.
2. Verify that the reviewed source revision is the revision used by the build.
3. Confirm that required regression, safety, and domain gate tests completed
   successfully.
4. Review the dependency and model provenance statements for unexpected sources.
5. Require an identified accountable approver; automated checks do not replace
   the approval decision.
6. Record the artifact digest, release channel, approval, and rollback owner.

## Fail closed

Stop the release when source-to-artifact lineage is incomplete, a signature does
not validate, or the test record does not describe the promoted artifact.

## Troubleshooting a provenance mismatch

Release provenance checks fail when the approved source revision and promoted
artifact do not share the same digest chain. This happens because a rebuild,
retag, or channel copy occurred after the recorded approval. Always bind the
approval record to the immutable artifact digest and reject the promotion when
the chain does not match.

## Completion evidence

Retain the digest, source revision, build record, test receipt, approval identity,
and release timestamp in the governed release log.
