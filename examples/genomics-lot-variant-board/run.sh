#!/usr/bin/env bash
# bash run.sh [--live]. Only --live invokes a model.
set -euo pipefail

fail() { printf '%s\n' "$*" >&2; exit 1; }
live=false
case "${1-}" in
    --live) live=true; shift ;;
esac
[[ $# == 0 ]] || fail "Usage: bash run.sh [--live]"

install='Download tokn for your OS from https://github.com/bhakthan/tokn-dist/releases/latest, add it to PATH or set TOKN_BIN to its full path, then retry bash run.sh.'
if [[ -n ${TOKN_BIN:-} ]]; then
    if [[ -x $TOKN_BIN ]]; then
        exe=$TOKN_BIN
    else
        exe=$(command -v "$TOKN_BIN") || fail "The offline board requires tokn with LoT support. $install"
    fi
else
    exe=$(command -v tokn 2>/dev/null || command -v tokn.exe 2>/dev/null) || fail "The offline board requires tokn with LoT support. $install"
fi
command -v mkdir >/dev/null || fail "The runner needs mkdir and tokn. Install your system core utilities, then retry. $install"
case "$exe" in
    /*|?:*) ;;
    *) exe="$PWD/$exe" ;;
esac
if [[ $0 == */* ]]; then cd -- "${0%/*}"; fi
mkdir -p outputs
export TOKN_NO_REGISTER=1 TOKN_NO_UPDATE_CHECK=1
export TOKN_GENOMICS_REFERENCE_INDEX=./demo-input/reference_index.json
export TOKN_LOG_FILE="$PWD/outputs/tokn.log"
"$exe" lot --help >/dev/null 2>&1 || fail "This binary does not support 'tokn lot --help'. $install"

configured() { [[ -n $1 && $1 != *'<'* && $1 != *'>'* ]]; }
if $live; then
    setup='Export one complete provider block from .env.example (replace placeholders), or omit --live.'
    provider=${NOSPACE_MODEL_PROVIDER:-}
    model=${NOSPACE_MODEL_NAME:-}
    case "$provider" in
        azure-openai)
            model=${AZURE_OPENAI_DEPLOYMENT:-}
            configured "${AZURE_OPENAI_ENDPOINT:-}" || fail "$setup"
            [[ ${AZURE_OPENAI_USE_DEFAULT_CREDENTIAL:-} == true ]] || configured "${AZURE_OPENAI_API_KEY:-}" || fail "$setup"
            ;;
        anthropic)
            if [[ ${ANTHROPIC_USE_DEFAULT_CREDENTIAL:-} == true ]]; then
                configured "${ANTHROPIC_BASE_URL:-}" || fail "$setup"
            else
                configured "${ANTHROPIC_API_KEY:-}" || fail "$setup"
                [[ -z ${ANTHROPIC_BASE_URL:-} ]] || configured "$ANTHROPIC_BASE_URL" || fail "$setup"
            fi
            ;;
        ollama) export TOKN_AIR_GAP=1 ;;
        *) fail "$setup" ;;
    esac
    configured "$model" || fail "$setup"
fi

lot_json() {
    local name=$1 expected=$2 code=0
    shift 2
    "$exe" lot "$@" --json --mcp-disabled >"outputs/$name.json" 2>"outputs/$name.stderr" || code=$?
    printf '%s -> %s\n' "$name" "$code"
    [[ $code == "$expected" || ($expected == live && $code -le 1) ]] ||
        fail "Unexpected exit $code. See outputs/$name.stderr and outputs/$name.json."
    report=$(<"outputs/$name.json")
    [[ $report == *"\"exit_code\": $code"* ]] || fail "Missing or inconsistent exit_code in $name.json."
}

expect() { [[ $report == *"$1"* ]] || fail "Missing expected result: $1"; }

# Keep deterministic stages offline without changing the operator's live policy.
(
    export TOKN_AIR_GAP=1
    lot_json abstract 1 abstract --file demo-input/board_memo.txt
    expect '"kind": "scope_ambiguity"'
    lot_json exon_depth 0 induce --examples demo-input/exon_depth_examples.json
    expect '"matched_holdout": 1'
    lot_json variant_filter 1 induce --examples demo-input/variant_filter_examples.json
    expect '"ambiguous_tie": true'
    expect '"consistent_count": 2'
    expect '"distinguishing_probe": {'
    expect '"probe_predictions": {'
    predictions=${report#*'"probe_predictions": {'}
    predictions=${predictions%%'"receipts":'*}
    [[ $predictions == *'"bool": true'* && $predictions == *'"bool": false'* ]] || fail 'Expected opposing predictions.'
    probe=${report#*'"distinguishing_probe": {'}
    probe=${probe%%'"probe_predictions":'*}
    probe=${probe//[[:space:]]/}
    [[ $probe == *'"depth_x":{"kind":"int","int":60}'* && $probe == *'"mq":{"kind":"int","int":50}'* &&
       $probe == *'"vaf_bps":{"kind":"int","int":2499}'* ]] || fail 'Unexpected QC probe.'
    printf 'QC probe: depth_x=60 mq=50 vaf_bps=2499\n'

    for id in 01 02 03 04 05; do
        frames=(frames/"${id}"_*.lot.json)
        [[ ${#frames[@]} == 1 && -f ${frames[0]} ]] || fail "Expected one frame for $id."
        case "$id" in
            01) verdict=unknown ;;
            02|04) verdict=proved ;;
            03) verdict=refuted ;;
            05) verdict=vacuous ;;
        esac
        if [[ $verdict == proved ]]; then
            lot_json "$id" 0 reduce --file "${frames[0]}" --emit-cert "outputs/$id.proof"
        else
            lot_json "$id" 1 reduce --file "${frames[0]}"
        fi
        expect '"verified": true'
        expect "\"overall_verdict\": \"$verdict\""
        digest=${report#*'"frame_digest": "'}
        root=${report#*'"root_digest": "'}
        printf '  %s  %s  root=%s\n' "$verdict" "${digest%%\"*}" "${root%%\"*}"
        case "$id" in
            01) expect '"open_holes": ['; expect '"scope_ambiguity"' ;;
            02) expect '"verified_facts": ['; expect '"MODUS_TOLLENS"'; expect '"unfolded_definitions": [' ;;
            03) expect '"InSilicoDamaging(SYN_G04)": false'; expect '"NeedsFunctionalAssay(SYN_G04)": true'
                expect '"toknish.evidence.class_below_floor"' ;;
            04) expect '"AFFINE_REPLAY"'; expect '"affine_witness": {' ;;
            05) expect '"inconsistent_premises": true' ;;
        esac
        if [[ $verdict == proved ]]; then
            read -r header <"outputs/$id.proof"
            [[ $header == toknish-proof-v1 ]] || fail "Invalid certificate $id."
            lot_json "verify-$id" 0 verify "outputs/$id.json"
            expect '"verified": true'
            "$exe" lot tokn "${frames[0]}" --out "outputs/$id.tokn" --mcp-disabled \
                >/dev/null 2>"outputs/contract-$id.stderr" || fail "Contract export failed for $id."
            [[ -s outputs/$id.tokn ]] || fail "Empty contract for $id."
            printf 'contract-%s -> 0\n' "$id"
        fi
    done

    # Keep the original certificate and all individual goal verdicts intact.
    good=$(<outputs/02.json)
    before='"overall_verdict": "proved"'
    after='"overall_verdict": "refuted"'
    bad=${good/"$before"/"$after"}
    [[ $bad != "$good" ]] || fail 'No verdict found to tamper with.'
    printf '%s\n' "$bad" >outputs/tampered.json
    lot_json verify-tampered 1 verify outputs/tampered.json
    expect '"verified": false'
    expect '"toknish.proof.invalid_cert"'
    printf 'Offline checks passed. See outputs/.\n'
)

if $live; then
    lot_json live live solve --provider "$provider" --model "$model" --explain "$(<demo-input/board_memo.txt)"
    "$exe" agent-run --mode genomics --repo-root . --prompt-file prompt.md --max-steps 50 \
        --model-provider "$provider" --model-name "$model" --mcp-disabled
fi
