# Project instructions: Claude Code + TOKN

This repository uses Claude Code for deep codebase navigation, careful refactors, interactive multi-file edits, and its normal terminal workflow. TOKN owns deterministic route planning, domain safety gates, sovereignty checks, bounded local scientific tools, and out-of-band transcript auditing. Do not recreate those controls as prompt-only rules or ad-hoc Python hooks.

## Before regulated or safety-sensitive work

1. Use the `tokn_route_harness` MCP tool when available. Supply the actual task, the appropriate `domain` and `mode`, and a clinician/operator-bound `live_case_id`. Never invent a case identifier or put real patient data in a routing preview. The returned plan is advisory, not execution authority.
2. For a CLI-only preview, use `tokn route harness --snapshot <reviewed-snapshot.json> --json`. A `blocked` or `needs_operator` result is a stop condition; do not bypass it by rewriting this file or asking another model to grade its own work.
3. For an authorized live precision-medicine run, use `tokn agent-run --mode precmed` (or the explicitly selected domain mode) and follow its domain gates. The active operator owns case binding and clinical decisions. Do not use the invalid global form `tokn --mode precmed`.
4. For synthetic-biology screening, inspect TOKN's `forbidden_families` obligation. TOKN enforces Anthropic exclusion across provider, model, and family labels and requires a distinct eligible verifier where the safety plan calls for one. Do not suggest that Claude Code can enforce this restriction on itself.
5. Before any outbound inference or MCP use, inspect `tokn sovereignty status --region <CH|EU|LOCAL> --json` and check every destination with `tokn sovereignty check <url> --region <region>`. Refuse an unbound or out-of-region endpoint; never silently loosen a locked `.nospace/sovereignty.json` policy.

## Code, science, and verification

- Use Claude Code for source-backed refactors and explicit edits. Inspect the diff and run the project's tests; do not claim a test passed unless the terminal receipt says it did.
- Prefer TOKN's deterministic, pure-Go local scientific/domain computation when available instead of approximating scientific results in prose. Keep source data local and synthetic for this example; never infer a clinical interpretation or treatment decision from an LLM summary.
- Ask TOKN for cross-family adversarial review on safety-critical work. If the plan cannot bind a second independent family, stop and surface the operator action.
- After a Claude Code session, the operator can audit its saved transcript out of band with `tokn integrity audit <transcript.json> --json`. This is not a Claude tool or prompt instruction. Report findings honestly, preserve the transcript as required by policy, and let the responsible human adjudicate them.

## Human control and permissions

- A licensed clinician or authorized study owner—not the model—approves variant interpretation, trial eligibility, or any clinical action.
- Treat every plan as advisory. Verify data provenance, workspace, case binding, jurisdiction, and test receipts before execution or release.
- Never invoke `claude --dangerously-skip-permissions`; keep Claude Code's normal permission prompts and inspect writes.
- Do not copy real PHI, credentials, trial records, or unpublished research into this walkthrough. Its fixtures are synthetic.