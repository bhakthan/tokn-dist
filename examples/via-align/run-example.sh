#!/usr/bin/env bash
set -euo pipefail
# Runs the offline VIA-align + AlphaFold3 diagnostic workflow using TOKN.
# Works on Linux, macOS, and WSL with zero external binaries or LLM keys.
TOKN_BIN="${TOKN_BIN:-tokn}"
cd "$(dirname "$0")"

echo "=== 1. Dependency preflight (doctor) ==="
"$TOKN_BIN" via-align doctor

echo ""
echo "=== 2. Verbatim Apache-2.0 license & Anthropic PBC credits ==="
"$TOKN_BIN" via-align credits | head -n 20

echo ""
echo "=== 3. Offline wwPDB 1MBO vs 1ASH DALI geometry score ==="
"$TOKN_BIN" via-align score data/1mbo.cif data/1ash.cif \
  --blocks "3-1:17,20-22:30,51-52:30,81-85:15,96-101:25,123-126:22"

echo ""
echo "=== 4. Offline AlphaFold3 two-domain preflight (pLDDT + token PAE + summary) ==="
"$TOKN_BIN" via-align inspect data/af3_two_domain_demo.pdb \
  --pae data/af3_two_domain_pae.json \
  --af3-summary data/af3_two_domain_summary.json

echo ""
echo "=== 5. Offline AlphaFold-aware triage of search hits (Markdown) ==="
"$TOKN_BIN" via-align analyze data/af3_demo_hits.tsv \
  --query data/af3_two_domain_demo.pdb \
  --pae data/af3_two_domain_pae.json \
  --af3-summary data/af3_two_domain_summary.json \
  --markdown
