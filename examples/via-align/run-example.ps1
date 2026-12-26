#!/usr/bin/env pwsh
# Runs the offline VIA-align + AlphaFold3 diagnostic workflow using TOKN.
# Works on Windows, macOS, and Linux with zero external binaries or LLM keys.
param(
    [string]$ToknBin = "tokn"
)
$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
    Write-Host "=== 1. Dependency preflight (doctor) ===" -ForegroundColor Cyan
    & $ToknBin via-align doctor --json | Out-Null
    Write-Host "OK: doctor JSON emitted"

    Write-Host "`n=== 2. Verbatim Apache-2.0 license & Anthropic PBC credits ===" -ForegroundColor Cyan
    $lic = (& $ToknBin via-align license) -join "`n"
    if ($lic -notmatch "Copyright 2026 Anthropic PBC" -or $lic -notmatch "Apache License") {
        throw "Expected intact Anthropic PBC Apache-2.0 license & NOTICE"
    }
    Write-Host "OK: Apache-2.0 LICENSE + NOTICE intact"

    Write-Host "`n=== 3. Offline wwPDB 1MBO vs 1ASH DALI geometry score ===" -ForegroundColor Cyan
    $scoreJson = & $ToknBin via-align score data/1mbo.cif data/1ash.cif --blocks "3-1:17,20-22:30,51-52:30,81-85:15,96-101:25,123-126:22" --json | ConvertFrom-Json
    Write-Host ("Engine={0} Aligned={1} Z={2} RMSD={3} Core={4}@{5} TMq={6} lDDT-CA={7}" -f `
        $scoreJson.engine, $scoreJson.aligned_pairs, $scoreJson.dali_z_score, $scoreJson.all_pair_rmsd_angstrom, `
        $scoreJson.core_fit_pairs, $scoreJson.core_fit_rmsd_angstrom, $scoreJson.tm_score_query, $scoreJson.lddt_ca)
    if ($scoreJson.engine -ne "tokn-go-diagnostics" -or $scoreJson.aligned_pairs -ne 139) {
        throw "Unexpected 1MBO/1ASH geometry output"
    }

    Write-Host "`n=== 4. Offline AlphaFold3 two-domain preflight (pLDDT + token PAE + summary) ===" -ForegroundColor Cyan
    $insp = & $ToknBin via-align inspect data/af3_two_domain_demo.pdb --pae data/af3_two_domain_pae.json --af3-summary data/af3_two_domain_summary.json --json | ConvertFrom-Json
    $domCount = $insp.protein_chains[0].pae.domains.Count
    Write-Host ("Detected {0} PAE rigid domains, {1} flexible linker(s), mean pLDDT={2}" -f `
        $domCount, $insp.protein_chains[0].pae.flexible_linker_count, $insp.protein_chains[0].plddt.mean)
    if ($domCount -ne 2) {
        throw "Expected 2 PAE rigid domains, got $domCount"
    }

    Write-Host "`n=== 5. Offline AlphaFold-aware triage of search hits ===" -ForegroundColor Cyan
    $triage = & $ToknBin via-align analyze data/af3_demo_hits.tsv --query data/af3_two_domain_demo.pdb --pae data/af3_two_domain_pae.json --af3-summary data/af3_two_domain_summary.json --json | ConvertFrom-Json
    Write-Host ("Hits={0} High={1} Inspect3D={2} Weak={3}" -f `
        $triage.total_hits, $triage.high_confidence_count, $triage.candidate_inspect_3d_count, $triage.weak_lead_count)
    $crossHit = $triage.hits | Where-Object { $_.hit.target -eq "cross_linker_candidate" }
    if ($crossHit.caution_flags -notcontains "caution_interdomain_pae") {
        throw "Expected caution_interdomain_pae flag on cross_linker_candidate"
    }
    Write-Host ("cross_linker_candidate caution flags: {0}" -f ($crossHit.caution_flags -join ", "))
    Write-Host "`nAll VIA-align example checks passed." -ForegroundColor Green
} finally {
    Pop-Location
}
