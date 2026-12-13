# Copilot CLI guidance for TOKN

Use these project rules together with the existing TOKN policy. TOKN natively reads this file and `.github/instructions/*.instructions.md` (including each file's `applyTo`); do not create a duplicate policy file or invent homegrown regex/firewall controls.

## Routing and residency

- For model/context/safety routing, use the reviewed MCP tool `tokn_route_harness` with the current complete snapshot, or ask the human to run `tokn route harness --snapshot <file> --json`. Preserve and report `plan_hash`, `status`, `execution_authority`, operator actions, and the token/context/intelligence receipts. This route is deterministic and advisory-only; do not claim it authorizes execution.
- Before recommending an inference, MCP, or telemetry endpoint, use `tokn sovereignty status --region DE --json` and `tokn sovereignty check <url> --region DE`. Honor `.nospace/sovereignty.json` and its verified `verified_resource_regions` bindings. Do not write a firewall wrapper, guess region from a hostname, or bypass a refusal.
- Treat a regionless Azure endpoint as unverified unless the exact host is bound to an owner-verified resource region.

## Domain-gated work

- For a Battery Passport review that the human explicitly requests TOKN to run, use `tokn agent-run --mode batterypass --repo-root . --prompt-file prompt.md` only after confirming an active trial/licence, provider setup, and scope. Surface cathode/declared-chemistry mismatches; never silently “correct” passport data or advance a blocked lifecycle.
- Use TOKN's existing `batterypass`, `esg`, and `finrisk` gates and deterministic validators rather than custom prompts or ad-hoc compliance scripts. Keep synthetic numbers labelled as synthetic and do not state legal compliance without evidence and human approval.
- If the work is handed to Copilot from a TOKN REPL, use `/conduct trust copilot-cli` under TOKN's trust rules. Never pass `--yolo` or `--allow-all-tools`; stop for human review of the trust verdict and diff.

## Evidence and integrity

- After an assisted coding session, when an approved transcript is available, ask the human to run `tokn integrity audit <transcript.json> --json`. Report `chain_valid` separately from anomaly signals. Treat `phantom_execution`, `outcome_inversion`, and `ungrounded_file_citation` as review blockers until checked against actual tool/test/file-read evidence.
- Never invent a test run, claim a command passed without its observed output, cite lines that were not read, or describe a locally valid hash chain as proof of correctness.
- Copilot CLI owns interactive repository navigation, code authoring, and GitHub issue/PR workflow. TOKN owns routing, sovereignty, domain gates, deterministic domain checks, and the integrity record. Do not recreate those controls in prompts or scripts.
