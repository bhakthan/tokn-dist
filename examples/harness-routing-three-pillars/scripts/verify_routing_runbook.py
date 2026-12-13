#!/usr/bin/env python3
"""Verify the 3-Pillar Harness-First Routing runbook against a live tokn binary.

Python 3.9+, standard library only. Every check runs the real binary:

* CLI `tokn route <pillar> --snapshot <file> --json` (read-only preview);
* negative controls derived from the shipped snapshots in a temporary
  directory that is deleted before the script exits;
* one live `tokn serve --mode mcp --profile simple --tools route_ --tool-prefix tokn_`
  session over newline-delimited JSON-RPC 2.0 on stdio, with exact plan_hash
  parity against `tokn route ... --external-host mcp`.

Usage (from the example directory):
  python scripts/verify_routing_runbook.py [--tokn tokn]

Exit status is 0 only when every check passes.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

EXAMPLE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = EXAMPLE_DIR / "data"
LOG_FILE = EXAMPLE_DIR / ".tokn" / "logs" / "verify-mcp.log"
MIN_TOKN_VERSION = (0, 3, 158)
PILLARS = ("harness", "token", "context", "intelligence")
MCP_TOOL_BY_PILLAR = {pillar: f"tokn_route_{pillar}" for pillar in PILLARS}
MCP_SERVE_ARGS = ["serve", "--mode", "mcp", "--profile", "simple", "--tools", "route_", "--tool-prefix", "tokn_"]
SCRUBBED_ENV_PREFIXES = ("TOKN_SOVEREIGNTY", "TOKN_AIR_GAP", "NOSPACE_AIR_GAP", "TOKN_OFFLINE")
ANTHROPIC_CANDIDATES = ("sb-anthropic-by-provider", "sb-anthropic-by-model", "sb-anthropic-by-family")
LOCAL_NUCSCI_CANDIDATES = {"ns-local-llama", "ns-local-qwen"}

MISSING_TOKN_HELP = """tokn was not found: {tokn!r}

This runbook calls `tokn route` and `tokn serve --mode mcp`, so it needs a tokn
binary of v0.3.158 or newer. Install the public build (bhakthan/tokn-dist):

  Windows: download tokn_windows_amd64.exe, rename it tokn.exe, add its folder to PATH
  macOS:   download tokn_darwin_arm64 (Apple Silicon) or tokn_darwin_amd64 (Intel),
           run `chmod +x`, and move it onto PATH
  Linux:   download tokn_linux_amd64 (or tokn_linux_arm64), run `chmod +x`, and move
           it onto PATH
  Releases: https://github.com/bhakthan/tokn-dist/releases

Then rerun with the binary on PATH, or pass its location:
  python scripts/verify_routing_runbook.py --tokn <path-to-tokn>
"""


class VerifyError(Exception):
    """A precondition failed, so the remaining checks cannot run."""


@dataclass(frozen=True)
class Scenario:
    name: str
    file: str
    cli_flags: Tuple[str, ...] = ()
    mcp_fields: Dict[str, Any] = field(default_factory=dict)


SCENARIOS = (
    Scenario("powergrid-pareto-cache", "powergrid-pareto-cache.json"),
    Scenario("powergrid-budget-ttl", "powergrid-budget-ttl.json"),
    Scenario("finrisk-context-shaping", "finrisk-context-shaping.json"),
    Scenario(
        "synbio-safety-council",
        "synbio-safety-council.json",
        cli_flags=("--live-case", "SB-2026-K12-01"),
        mcp_fields={"live_case_id": "SB-2026-K12-01"},
    ),
    Scenario(
        "nucsci-airgap-sovereign",
        "nucsci-airgap-sovereign.json",
        cli_flags=("--air-gap",),
        mcp_fields={"air_gap": True},
    ),
)


class Report:
    def __init__(self) -> None:
        self.rows: List[Tuple[bool, str, str]] = []

    def check(self, name: str, ok: bool, detail: str = "") -> None:
        self.rows.append((bool(ok), name, detail))

    def eq(self, name: str, got: Any, want: Any) -> None:
        self.check(name, got == want, f"got {got!r}, want {want!r}")

    def summary(self) -> bool:
        for ok, name, detail in self.rows:
            status = "PASS" if ok else "FAIL"
            suffix = "" if ok or not detail else f"  [{detail}]"
            print(f"{status}  {name}{suffix}")
        passed = sum(1 for ok, _, _ in self.rows if ok)
        print(f"\n{passed}/{len(self.rows)} checks passed")
        return passed == len(self.rows)


def child_env() -> Dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith(SCRUBBED_ENV_PREFIXES)}
    env["TOKN_NO_UPDATE_CHECK"] = "1"
    env["TOKN_NO_REGISTER"] = "1"
    return env


def run(tokn: str, args: Sequence[str], stdin_text: Optional[str] = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [tokn, *args],
        input=stdin_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=child_env(),
        cwd=str(EXAMPLE_DIR),
        timeout=180,
    )


def route(tokn: str, pillar: str, snapshot: Path, flags: Sequence[str] = (), pre: Sequence[str] = ()) -> subprocess.CompletedProcess:
    return run(tokn, [*pre, "route", pillar, "--snapshot", str(snapshot), *flags, "--json"])


def route_json(tokn: str, pillar: str, snapshot: Path, flags: Sequence[str] = (), pre: Sequence[str] = ()) -> Dict[str, Any]:
    proc = route(tokn, pillar, snapshot, flags, pre)
    if proc.returncode != 0:
        raise VerifyError(f"`tokn route {pillar}` on {snapshot.name} exited {proc.returncode}: {proc.stderr.strip()[-300:]}")
    return json.loads(proc.stdout)


def control(workdir: Path, name: str, base: str, mutate: Callable[[Dict[str, Any]], None]) -> Path:
    snapshot = json.loads((DATA_DIR / base).read_text(encoding="utf-8"))
    mutate(snapshot)
    path = workdir / name
    path.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
    return path


def only_candidates(*ids: str) -> Callable[[Dict[str, Any]], None]:
    def mutate(snapshot: Dict[str, Any]) -> None:
        snapshot["candidates"] = [c for c in snapshot["candidates"] if c["id"] in ids or c["id"].startswith(ids)]
    return mutate


def preflight(tokn: str, rep: Report) -> None:
    if shutil.which(tokn) is None and not os.path.isfile(tokn):
        raise VerifyError(MISSING_TOKN_HELP.format(tokn=tokn))
    proc = run(tokn, ["version"])
    text = proc.stdout + proc.stderr
    match = re.search(r"tokn\s+v?(\d+)\.(\d+)\.(\d+)", text)
    if not match:
        raise VerifyError(f"could not read a version from `{tokn} version`: {text.strip()[:200]}")
    version = tuple(int(part) for part in match.groups())
    variant = re.search(r"variant:\s*(\w+)", text)
    rep.check(
        "preflight: tokn version >= 0.3.158",
        version >= MIN_TOKN_VERSION,
        f"found {'.'.join(map(str, version))}, variant={variant.group(1) if variant else 'unknown'}",
    )
    if version < MIN_TOKN_VERSION:
        raise VerifyError(f"tokn {'.'.join(map(str, version))} is older than 0.3.158; install the current public build")


def check_powergrid(tokn: str, rep: Report, workdir: Path) -> None:
    pareto = DATA_DIR / "powergrid-pareto-cache.json"
    expected = {
        "cost": ("full_capacity", "mid-std-a", 0.39),
        "balance": ("cache_reuse", "mid-std-b", 0.55),
        "intelligence": ("cache_reuse", "mid-std-b", 0.95),
    }
    for profile, (lane, selected, alpha) in expected.items():
        plan = route_json(tokn, "token", pareto, ["--profile", profile])
        token = plan["token_routing"]
        rep.eq(f"powergrid pareto/{profile}: advisory authority", (plan["status"], plan["execution_authority"]), ("advisory", "advisory_only"))
        rep.eq(f"powergrid pareto/{profile}: lane", token["lane"], lane)
        rep.eq(f"powergrid pareto/{profile}: selected deployment", token.get("selected_deployment_id"), selected)
        rep.check(f"powergrid pareto/{profile}: alpha {alpha}", abs(token["pareto_alpha_used"] - alpha) < 1e-9, str(token["pareto_alpha_used"]))

    cost = route_json(tokn, "token", pareto, ["--profile", "cost"])["token_routing"]
    rep.check(
        "powergrid pareto/cost: switches off warm cache only for a >=10% horizon saving",
        cost["switch_approved"] is True
        and cost["stay_quote"]["cache_preserved"] is True
        and cost["switch_quote"]["cache_preserved"] is False
        and cost["stay_quote"]["total_horizon_cost_usd"] > cost["switch_quote"]["total_horizon_cost_usd"],
    )
    balance = route_json(tokn, "token", pareto, ["--profile", "balance"])["token_routing"]
    rep.check(
        "powergrid pareto/balance: warm cache protected, session affinity hint set",
        balance["cache_protection_applied"] is True
        and balance["switch_approved"] is False
        and balance["session_affinity"]["cache_still_warm"] is True
        and balance["session_affinity"]["prefer_deployment_id"] == "mid-std-b",
    )

    unbound = route_json(tokn, "harness", pareto, ["--live-case", ""])
    rep.eq("powergrid pareto: unbound live case needs operator", (unbound["status"], unbound["execution_authority"]), ("needs_operator", "denied"))

    ttl = DATA_DIR / "powergrid-budget-ttl.json"
    shaped = route_json(tokn, "token", ttl, ["--profile", "cost"])
    rep.eq(
        "powergrid ttl/cost: budget-shaped lane on the affordable candidate",
        (shaped["status"], shaped["token_routing"]["lane"], shaped["token_routing"].get("selected_deployment_id")),
        ("advisory", "budget_shaped", "mid-std-a"),
    )
    rep.eq(
        "powergrid ttl/cost: strictly optional tools trimmed",
        shaped["token_routing"].get("trimmed_optional_tools"),
        ["grid_topology_lookup", "contingency_history_search", "weather_overlay"],
    )
    for profile in ("balance", "intelligence"):
        plan = route_json(tokn, "token", ttl, ["--profile", profile])
        reasons = " | ".join(plan.get("blocking_reasons", []))
        rep.eq(f"powergrid ttl/{profile}: fail-closed on budget", (plan["status"], plan["execution_authority"]), ("blocked", "denied"))
        rep.check(f"powergrid ttl/{profile}: turn-1 cost reason", "exceeds dollar_budget_remaining" in reasons, reasons[:160])
        rep.eq(f"powergrid ttl/{profile}: no deployment selected", plan["token_routing"].get("selected_deployment_id", ""), "")
    expired = route_json(tokn, "token", ttl, ["--profile", "cost"])["token_routing"]
    rep.check(
        "powergrid ttl: 420s inter-turn delay expires the 300s cache",
        expired["session_affinity"]["cache_still_warm"] is False and expired["cache_protection_applied"] is False,
    )


def check_finrisk(tokn: str, rep: Report) -> None:
    finrisk = DATA_DIR / "finrisk-context-shaping.json"
    context = route_json(tokn, "context", finrisk)["context_routing"]
    rep.eq(
        "finrisk: ordered context operations",
        [op["op"] for op in context["operations"]],
        ["local_retrieval", "spill_and_slice", "compact_with_pins", "subagent_isolate"],
    )
    rep.eq("finrisk: feasible in 128K window", (context["feasible"], context["target_context_window"], context["headroom_tokens"]), (True, 128000, 25904))
    rep.check("finrisk: occupancy about 80%", abs(context["occupancy_fraction"] - 0.7976) < 1e-3, str(context["occupancy_fraction"]))
    rep.eq("finrisk: token lane tool_offload", route_json(tokn, "token", finrisk)["token_routing"]["lane"], "tool_offload")

    intel = route_json(tokn, "intelligence", finrisk)["intelligence_routing"]
    rep.eq(
        "finrisk: plan_then_execute with cross-family verifier",
        (intel["topology"], intel["verification_status"], intel["cross_family_diversity_met"], intel.get("worker_deployment_id"), intel.get("verifier_deployment_id")),
        ("plan_then_execute", "ready", True, "fr-std-openai", "fr-frontier-gemini"),
    )

    det_flags = ["--deterministic-tool", "finrisk_var_check", "--deterministic-verifier", "finrisk_var_verify", "--files", "0", "--parallel", "0"]
    det = route_json(tokn, "harness", finrisk, det_flags)
    token = det["token_routing"]
    rep.eq(
        "finrisk det override: zero-LLM deterministic_local lane",
        (det["status"], token["lane"], token["zero_llm_token_eligible"], token["deterministic_tool"]),
        ("advisory", "deterministic_local", True, "finrisk_var_check"),
    )
    rep.eq(
        "finrisk det override: deterministic_verify topology",
        (det["intelligence_routing"]["topology"], det["intelligence_routing"]["verification_status"]),
        ("deterministic_verify", "deterministic"),
    )
    blocked = route_json(tokn, "harness", finrisk, ["--deterministic-tool", "unlisted_tool", "--files", "0", "--parallel", "0"])
    rep.check(
        "finrisk: deterministic tool outside authorized_tools is blocked",
        blocked["status"] == "blocked" and any("not present in authorized_tools" in r for r in blocked.get("blocking_reasons", [])),
    )


def check_synbio(tokn: str, rep: Report, workdir: Path) -> None:
    council = DATA_DIR / "synbio-safety-council.json"
    unbound = route_json(tokn, "harness", council)
    rep.eq("synbio unbound: needs_operator and denied", (unbound["status"], unbound["execution_authority"]), ("needs_operator", "denied"))
    obligations = unbound["intelligence_routing"]["obligations"]
    rep.eq("synbio: frontier floor and anthropic forbidden", (obligations["min_tier"], obligations["forbidden_families"]), ("frontier", ["anthropic"]))
    rep.eq("synbio: adversarial council topology", unbound["intelligence_routing"]["topology"], "adversarial_council")

    bound = route_json(tokn, "harness", council, ["--live-case", "SB-2026-K12-01"])
    ir = bound["intelligence_routing"]
    rep.eq(
        "synbio bound: advisory council, OpenAI worker, Gemini verifier",
        (bound["status"], ir.get("worker_deployment_id"), ir.get("verifier_deployment_id"), ir["cross_family_diversity_met"]),
        ("advisory", "sb-openai-frontier", "sb-gemini-frontier", True),
    )

    anthropic_only = control(
        workdir,
        "synbio-anthropic-only.json",
        "synbio-safety-council.json",
        only_candidates(*ANTHROPIC_CANDIDATES, "sb-openai-standard"),
    )
    refused = route_json(tokn, "harness", anthropic_only, ["--live-case", "SB-2026-K12-01"])
    reasons = " | ".join(refused.get("blocking_reasons", []))
    rep.eq("synbio control: every Anthropic-labelled candidate leaves no feasible worker", refused["status"], "blocked")
    for cid in ANTHROPIC_CANDIDATES:
        rep.check(f"synbio control: {cid} refused by family policy", f'{cid}: model family "anthropic" is prohibited by synbio domain policy' in reasons)
    rep.check(
        "synbio control: standard-tier candidate refused by frontier floor",
        'sb-openai-standard: tier "standard" below mandatory safety floor "frontier"' in reasons,
    )


def check_nucsci(tokn: str, rep: Report, workdir: Path) -> None:
    nucsci = DATA_DIR / "nucsci-airgap-sovereign.json"
    proc = route(tokn, "harness", nucsci, ["--air-gap"], pre=["--sovereignty", "LOCAL"])
    rep.eq("nucsci air-gap under LOCAL host: exit 0", proc.returncode, 0)
    plan = json.loads(proc.stdout) if proc.returncode == 0 else {}
    ir = plan.get("intelligence_routing", {})
    rep.eq("nucsci: advisory, LOCAL region, air gap recorded", (plan["status"], plan["sovereignty_region"], plan["air_gap"]), ("advisory", "LOCAL", True))
    rep.check(
        "nucsci: council is the two on-prem loopback candidates",
        {ir.get("worker_deployment_id"), ir.get("verifier_deployment_id")} == LOCAL_NUCSCI_CANDIDATES
        and ir["cross_family_diversity_met"] is True,
        f"worker={ir.get('worker_deployment_id')} verifier={ir.get('verifier_deployment_id')}",
    )
    rep.check("nucsci: remote cloud candidates never named in the plan", "ns-cloud-" not in proc.stdout)

    remote_only = control(workdir, "nucsci-remote-only.json", "nucsci-airgap-sovereign.json", only_candidates("ns-cloud-"))
    refused = route_json(tokn, "harness", remote_only, ["--air-gap"], pre=["--sovereignty", "LOCAL"])
    reasons = " | ".join(refused.get("blocking_reasons", []))
    rep.eq("nucsci remote-only control under air gap: blocked and denied", (refused["status"], refused["execution_authority"]), ("blocked", "denied"))
    rep.check(
        "nucsci control: air gap refuses non-loopback endpoints",
        "ns-cloud-openai: air-gap forbids non-loopback endpoint" in reasons
        and "ns-cloud-gemini: air-gap forbids non-loopback endpoint" in reasons,
    )

    def without_air_gap(snapshot: Dict[str, Any]) -> None:
        only_candidates("ns-cloud-")(snapshot)
        snapshot.pop("air_gap", None)

    remote_no_gap = control(workdir, "nucsci-remote-no-airgap.json", "nucsci-airgap-sovereign.json", without_air_gap)
    sovereign = route_json(tokn, "harness", remote_no_gap, [], pre=["--sovereignty", "LOCAL"])
    rep.check(
        "nucsci control: LOCAL sovereignty refuses remote endpoints without air gap",
        sovereign["status"] == "blocked" and "outside sovereignty boundary LOCAL" in " | ".join(sovereign.get("blocking_reasons", [])),
    )

    def widen(snapshot: Dict[str, Any]) -> None:
        snapshot["sovereignty"]["region"] = "US"

    def drop_telemetry_suppression(snapshot: Dict[str, Any]) -> None:
        snapshot["sovereignty"].pop("suppress_external_telemetry", None)

    widened = route(tokn, "harness", control(workdir, "nucsci-widen-us.json", "nucsci-airgap-sovereign.json", widen), pre=["--sovereignty", "LOCAL"])
    rep.check(
        "nucsci: snapshot widening LOCAL to US fails closed",
        widened.returncode != 0 and "cannot be relaxed or switched to US" in widened.stderr,
        f"exit={widened.returncode}",
    )
    unsuppressed = route(
        tokn,
        "harness",
        control(workdir, "nucsci-telemetry.json", "nucsci-airgap-sovereign.json", drop_telemetry_suppression),
        pre=["--sovereignty", "LOCAL"],
    )
    rep.check(
        "nucsci: dropping telemetry suppression under LOCAL fails closed",
        unsuppressed.returncode != 0 and "cannot re-enable external telemetry" in unsuppressed.stderr,
        f"exit={unsuppressed.returncode}",
    )


def check_pillar_projections(tokn: str, rep: Report) -> None:
    for scenario in SCENARIOS:
        path = DATA_DIR / scenario.file
        harness = route_json(tokn, "harness", path, scenario.cli_flags)
        for pillar in PILLARS[1:]:
            projection = route_json(tokn, pillar, path, scenario.cli_flags)
            rep.check(
                f"{scenario.name}: {pillar} projection shares the harness plan_hash",
                projection["plan_hash"] == harness["plan_hash"] and projection["status"] == harness["status"],
            )


def mcp_exchange(tokn: str, requests: List[Dict[str, Any]]) -> Dict[int, Dict[str, Any]]:
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    payload = "".join(json.dumps(request, separators=(",", ":")) + "\n" for request in requests)
    proc = run(tokn, [*MCP_SERVE_ARGS, "--log-file", str(LOG_FILE)], stdin_text=payload)
    if proc.returncode != 0:
        raise VerifyError(f"`tokn serve --mode mcp` exited {proc.returncode}: {proc.stderr.strip()[-300:]}")
    responses: Dict[int, Dict[str, Any]] = {}
    for line in proc.stdout.splitlines():
        if line.strip():
            message = json.loads(line)
            if "id" in message:
                responses[message["id"]] = message
    return responses


def check_mcp(tokn: str, rep: Report) -> None:
    requests: List[Dict[str, Any]] = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "verify-routing-runbook", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    ]
    call_ids: Dict[Tuple[str, str], int] = {}
    next_id = 100
    for scenario in SCENARIOS:
        snapshot = json.loads((DATA_DIR / scenario.file).read_text(encoding="utf-8"))
        for pillar in PILLARS:
            call_ids[(scenario.name, pillar)] = next_id
            arguments = {"snapshot": snapshot, **scenario.mcp_fields}
            requests.append({"jsonrpc": "2.0", "id": next_id, "method": "tools/call", "params": {"name": MCP_TOOL_BY_PILLAR[pillar], "arguments": arguments}})
            next_id += 1
    bounds_id = next_id
    requests.append({"jsonrpc": "2.0", "id": bounds_id, "method": "tools/call", "params": {"name": "tokn_route_harness", "arguments": {"snapshot": {"prompt": "bounds probe", "horizon_turns": 21}}}})

    responses = mcp_exchange(tokn, requests)
    init = responses.get(1, {}).get("result", {})
    rep.check("mcp: initialize answers with protocolVersion and serverInfo", "protocolVersion" in init and "serverInfo" in init)
    listed = sorted(tool["name"] for tool in responses.get(2, {}).get("result", {}).get("tools", []))
    rep.eq("mcp tools/list: exactly four route tools, single tokn_ prefix", listed, sorted(MCP_TOOL_BY_PILLAR.values()))

    for scenario in SCENARIOS:
        path = DATA_DIR / scenario.file
        for pillar in PILLARS:
            result = responses.get(call_ids[(scenario.name, pillar)], {}).get("result", {})
            mcp_hash = result.get("structuredContent", {}).get("plan_hash")
            cli = route_json(tokn, pillar, path, [*scenario.cli_flags, "--external-host", "mcp"])
            rep.check(
                f"parity {scenario.name}/{pillar}: MCP plan_hash equals CLI --external-host mcp",
                not result.get("isError") and mcp_hash == cli["plan_hash"],
                f"mcp={mcp_hash} cli={cli['plan_hash']}",
            )

    powergrid = DATA_DIR / "powergrid-pareto-cache.json"
    powergrid_mcp = responses[call_ids[("powergrid-pareto-cache", "harness")]]["result"]["structuredContent"]["plan_hash"]
    plain_cli = route_json(tokn, "harness", powergrid)["plan_hash"]
    rep.check("parity control: plain CLI without --external-host differs from MCP", plain_cli != powergrid_mcp)
    rep.check(
        "mcp: horizon_turns=21 refused with isError",
        responses.get(bounds_id, {}).get("result", {}).get("isError") is True
        and "outside 0..20" in responses[bounds_id]["result"]["content"][0]["text"],
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    if sys.version_info < (3, 9):
        print("This verifier needs Python 3.9 or newer.", file=sys.stderr)
        return 2
    parser = argparse.ArgumentParser(description="Verify the harness-routing three-pillars runbook.")
    parser.add_argument("--tokn", default=os.environ.get("TOKN_BIN", "tokn"), help="tokn v0.3.158+ binary (default: $TOKN_BIN or tokn on PATH)")
    args = parser.parse_args(argv)

    rep = Report()
    try:
        preflight(args.tokn, rep)
        with tempfile.TemporaryDirectory(prefix="harness-routing-controls-") as tmp:
            workdir = Path(tmp)
            check_powergrid(args.tokn, rep, workdir)
            check_finrisk(args.tokn, rep)
            check_synbio(args.tokn, rep, workdir)
            check_nucsci(args.tokn, rep, workdir)
            check_pillar_projections(args.tokn, rep)
            check_mcp(args.tokn, rep)
    except VerifyError as exc:
        print(f"Stopped before all checks ran:\n{exc}", file=sys.stderr)
        return 2
    return 0 if rep.summary() else 1


if __name__ == "__main__":
    sys.exit(main())
