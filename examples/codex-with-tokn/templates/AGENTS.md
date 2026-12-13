# Shared Codex CLI + TOKN guidance

This project is the fictional Ironbridge walkthrough. All checked-in fixtures
are synthetic; never treat them as production grid, robotics, air-quality,
regulatory, or safety policy.

## Work split

- Use Codex for code navigation, patching, build/test iteration, and explaining
  diffs inside the sandbox configured by the operator.
- Do not recreate domain calculations, safety checks, regional policy, token
  routing, or behavioral audit logic in scripts. Use TOKN's reviewed tools.
- A `tokn route harness` result is advisory only. It does not execute a task,
  authorize a model call, prove Codex followed the plan, or authorize equipment.
- Keep a human responsible for tool authorization, endpoint policy, code review,
  test-scope decisions, and any physical or regulatory action.

## When to ask TOKN

- Before a large log, multi-file change, or repeated retry, call
  `tokn_route_harness` and preserve its token, context, and intelligence
  recommendations. For CLI parity, include `--external-host mcp` and keep
  `authorized_tools` in the snapshot.
- Before sending data to an endpoint, run `tokn sovereignty status --region US
  --json` or check the exact endpoint with
  `tokn sovereignty check <url> --region US`. Factory-floor work must use
  `--air-gap` and `--sovereignty LOCAL`, and must refuse every external URL.
- Before approximating a domain operation, inspect
  `tokn toolsvc list --json` and use the registered service. Use reviewed
  operations such as `physai.plan_collision_free_path`,
  `physai.submit_safety_audit`, and `atmchem.compute_rrf_attainment`; do not
  ask a model to derive their physics or regulatory arithmetic.
- For a bounded domain task, use the correct command form:
  `tokn agent-run --mode powergrid`, `tokn agent-run --mode physai`, or
  `tokn agent-run --mode atmchem`. Never use the invalid global form
  `tokn --mode <domain>`.
- After an automated Codex or agent run, export the provider-message transcript
  and audit it out of band with
  `tokn integrity audit <transcript.json> --json`. Do not expose integrity
  audit as an agent tool or treat a clean score as proof of code correctness.

## Safety and delegation

- Keep all production credentials in an approved secret manager. Do not put
  them in prompts, command arguments, `.env`, fixture files, or logs.
- Never pass `--yolo` or `--full-auto`. Use TOKN `/conduct trust codex` only for
  read-only work, and independently inspect the Codex sandbox and working tree.
- Stop if a route is blocked, a sovereignty check refuses, a required verifier
  is unavailable, or a domain gate is inconclusive. Explain the blocker; do not
  silently shrink test scope or weaken a gate.
- The synthetic snapshots are test inputs, not authority to run live work.
