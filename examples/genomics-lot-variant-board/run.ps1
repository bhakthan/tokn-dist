# Run from PowerShell: .\run.ps1 [-Live]. Only -Live invokes a model.
[CmdletBinding()]
param([switch]$Live)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$utf8 = [Text.UTF8Encoding]::new($false)
$install = 'Download tokn for your OS from https://github.com/bhakthan/tokn-dist/releases/latest, add it to PATH or set $env:TOKN_BIN to its full path, then retry .\run.ps1.'
$requested = if ($env:TOKN_BIN) { $env:TOKN_BIN } else { 'tokn' }
$exe = (Get-Command -Name $requested -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1).Source
if (-not $exe) {
    [Console]::Error.WriteLine("The offline board requires tokn with LoT support. $install")
    exit 2
}

function Invoke-Lot {
    param([string]$Name, [int[]]$Expected, [string[]]$Arguments)
    $lines = & $exe lot @Arguments --json --mcp-disabled 2> "$out\$Name.stderr"
    $code = $LASTEXITCODE
    $text = ($lines -join "`n") + "`n"
    [IO.File]::WriteAllText("$out\$Name.json", $text, $utf8)
    Write-Host "$Name -> $code"
    if ($code -notin $Expected) { throw "Unexpected exit $code for $Name. See outputs/$Name.stderr and outputs/$Name.json." }
    $result = ConvertFrom-Json -InputObject $text
    if ($result.exit_code -ne $code) { throw "Missing or inconsistent exit_code in $Name.json." }
    return $result
}

$saved = @{}
foreach ($key in 'TOKN_NO_REGISTER','TOKN_NO_UPDATE_CHECK','TOKN_GENOMICS_REFERENCE_INDEX','TOKN_LOG_FILE','TOKN_AIR_GAP') {
    $saved[$key] = [Environment]::GetEnvironmentVariable($key)
}
$encoding = [Console]::OutputEncoding
Push-Location $PSScriptRoot
try {
    [Console]::OutputEncoding = $utf8
    $env:TOKN_NO_REGISTER = '1'
    $env:TOKN_NO_UPDATE_CHECK = '1'
    $env:TOKN_GENOMICS_REFERENCE_INDEX = './demo-input/reference_index.json'
    $env:TOKN_AIR_GAP = '1'
    $out = (New-Item -ItemType Directory -Path '.\outputs' -Force).FullName
    $env:TOKN_LOG_FILE = Join-Path $out 'tokn.log'
    & $exe lot --help *> $null
    if ($LASTEXITCODE -ne 0) { throw "This binary does not support 'tokn lot --help'. $install" }

    if ($Live) {
        $provider = $env:NOSPACE_MODEL_PROVIDER
        $model = $env:NOSPACE_MODEL_NAME
        $setup = 'Export one complete provider block from .env.example (replace placeholders), or omit -Live.'
        switch ($provider) {
            'azure-openai' {
                $model = $env:AZURE_OPENAI_DEPLOYMENT
                if (-not $env:AZURE_OPENAI_ENDPOINT -or $env:AZURE_OPENAI_ENDPOINT -match '[<>]' -or
                    ($env:AZURE_OPENAI_USE_DEFAULT_CREDENTIAL -ne 'true' -and
                     (-not $env:AZURE_OPENAI_API_KEY -or $env:AZURE_OPENAI_API_KEY -match '[<>]'))) { throw $setup }
            }
            'anthropic' {
                if ($env:ANTHROPIC_BASE_URL -match '[<>]') { throw $setup }
                if ($env:ANTHROPIC_USE_DEFAULT_CREDENTIAL -eq 'true') {
                    if (-not $env:ANTHROPIC_BASE_URL) { throw $setup }
                } elseif (-not $env:ANTHROPIC_API_KEY -or $env:ANTHROPIC_API_KEY -match '[<>]') { throw $setup }
            }
            'ollama' {}
            default { throw $setup }
        }
        if (-not $model -or $model -match '[<>]') { throw $setup }
    }

    $memo = Invoke-Lot 'abstract' 1 @('abstract','--file','demo-input/board_memo.txt')
    if ('scope_ambiguity' -notin $memo.abstraction.blocking_ambiguities.kind) { throw 'Missing scope block.' }
    $list = Invoke-Lot 'exon_depth' 0 @('induce','--examples','demo-input/exon_depth_examples.json')
    if ($list.induction.best.matched_holdout -ne 1) { throw 'Exon holdout failed.' }
    $qc = Invoke-Lot 'variant_filter' 1 @('induce','--examples','demo-input/variant_filter_examples.json')
    $ind = $qc.induction
    $probe = $ind.distinguishing_probe.fields
    $votes = $ind.probe_predictions.PSObject.Properties.Value.bool
    if (-not $ind.ambiguous_tie -or $ind.tied_ids.Count -ne 2 -or
        $probe.depth_x.int -ne 60 -or $probe.mq.int -ne 50 -or $probe.vaf_bps.int -ne 2499 -or
        $true -notin $votes -or $false -notin $votes) { throw 'Expected two QC rules and opposing probe predictions.' }
    Write-Host "QC probe: depth_x=$($probe.depth_x.int) mq=$($probe.mq.int) vaf_bps=$($probe.vaf_bps.int)"

    $verdicts = [ordered]@{'01'='unknown'; '02'='proved'; '03'='refuted'; '04'='proved'; '05'='vacuous'}
    foreach ($id in $verdicts.Keys) {
        $frame = (Get-Item ".\frames\${id}_*.lot.json").FullName
        $opts = @('reduce','--file',$frame)
        $proved = $verdicts[$id] -eq 'proved'
        if ($proved) { $opts += @('--emit-cert',"$out\$id.proof") }
        $report = Invoke-Lot $id ([int](-not $proved)) $opts
        $r = $report.reduction
        if (-not $report.verified -or $r.overall_verdict -ne $verdicts[$id]) { throw "Unexpected result for $id." }
        Write-Host "  $($r.overall_verdict)  $($r.frame_digest)  root=$($report.certificate.root_digest)"
        switch ($id) {
            '01' { if ('scope_ambiguity' -notin $r.axiom_ledger.open_holes) { throw 'Missing open hole.' } }
            '02' {
                if (-not $r.axiom_ledger.verified_facts -or $r.axiom_ledger.classical_axioms -or
                    'MODUS_TOLLENS' -notin $r.goals[1].derivation.rule -or
                    'ClinicalSignOutReady' -notin $r.axiom_ledger.unfolded_definitions) { throw 'Unexpected deduction ledger.' }
            }
            '03' {
                if ($r.goals[0].countermodel.'InSilicoDamaging(SYN_G04)' -ne $false -or
                    $r.goals[0].countermodel.'NeedsFunctionalAssay(SYN_G04)' -ne $true -or
                    $r.goals[1].verdict -ne 'refuted' -or $r.goals[2].verdict -ne 'unknown' -or
                    $r.goals[2].diagnostic.code -ne 'toknish.evidence.class_below_floor') { throw 'Missing countermodel or evidence refusal.' }
            }
            '04' {
                if ($r.goals.Count -ne 2 -or ($r.goals | Where-Object { 'AFFINE_REPLAY' -notin $_.derivation.rule })) { throw 'Expected two affine replays.' }
            }
            '05' { if (-not $r.inconsistent_premises) { throw 'Expected inconsistent premises.' } }
        }
        if ($proved) {
            if ((Get-Content "$out\$id.proof" -TotalCount 1) -ne 'toknish-proof-v1') { throw "Invalid certificate $id." }
            $check = Invoke-Lot "verify-$id" 0 @('verify',"$out\$id.json")
            if (-not $check.verified) { throw "Failed replay for $id." }
            & $exe lot tokn $frame --out "$out\$id.tokn" --mcp-disabled 2> "$out\contract-$id.stderr" | Out-Null
            if ($LASTEXITCODE -ne 0 -or -not (Get-Item "$out\$id.tokn").Length) { throw "Contract export failed for $id." }
            Write-Host "contract-$id -> 0"
        }
    }

    # Alter only the aggregate verdict, preserving valid JSON and the original bundle.
    $good = [IO.File]::ReadAllText("$out\02.json")
    $bad = $good.Replace('"overall_verdict": "proved"', '"overall_verdict": "refuted"')
    if ($bad -eq $good) { throw 'No verdict found to tamper with.' }
    [IO.File]::WriteAllText("$out\tampered.json", $bad, $utf8)
    $rejected = Invoke-Lot 'verify-tampered' 1 @('verify',"$out\tampered.json")
    if ($rejected.verified -ne $false -or $rejected.diagnostic.code -ne 'toknish.proof.invalid_cert') { throw 'Tamper not rejected.' }
    Write-Host 'Offline checks passed. See outputs/.'

    if ($Live) {
        if ($provider -ne 'ollama') { [Environment]::SetEnvironmentVariable('TOKN_AIR_GAP', $saved.TOKN_AIR_GAP) }
        $text = [IO.File]::ReadAllText((Resolve-Path '.\demo-input\board_memo.txt').Path)
        $null = Invoke-Lot 'live' @(0,1) @('solve','--provider',$provider,'--model',$model,'--explain',$text)
        & $exe agent-run --mode genomics --repo-root . --prompt-file prompt.md --max-steps 50 --model-provider $provider --model-name $model --mcp-disabled
        if ($LASTEXITCODE -ne 0) { throw "Genomics agent exited $LASTEXITCODE." }
    }
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
} finally {
    Pop-Location
    [Console]::OutputEncoding = $encoding
    foreach ($key in $saved.Keys) { [Environment]::SetEnvironmentVariable($key, $saved[$key]) }
}
exit 0
