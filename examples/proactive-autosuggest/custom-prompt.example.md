Propose the single best next user steering prompt for the active coding session based strictly on the observed repository files, recent tool outputs, and test results.

Priorities:
1. Prefer fixing verified failing tests and missing boundary guards (such as overdraft rejection or divide-by-zero checks) before adding unrelated changes.
2. Follow any bug fix immediately with a focused regression test for the edge case.
3. Keep the proposed prompt concise, directly actionable, and free of `<placeholder>` templates or destructive shell commands.

Output contract:
- Respond with ONLY one compact JSON object on a single line:
  `{"text":"<concrete next instruction>","reason":"<3-8 word gap summary>"}`
- Do not emit markdown code fences, extra keys, or surrounding prose.
