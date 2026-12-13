#!/usr/bin/env python3
"""Offline integration verifier for the Claude Code + TOKN walkthrough."""

import argparse
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path


EXAMPLE_ROOT = Path(__file__).resolve().parents[1]
DATA = EXAMPLE_ROOT / "data"
ROUTE_TOOLS = {
    "tokn_route_harness",
    "tokn_route_token",
    "tokn_route_context",
    "tokn_route_intelligence",
}
REQUIRED_RESOURCES = {
    "tokn://introspect/contract",
    "tokn://lessons/harness-routing",
    "tokn://lessons/sovereignty",
    "tokn://lessons/precmed",
}


class VerificationError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise VerificationError(message)


def run(command, cwd, env, expected=0, timeout=60):
    try:
        completed = subprocess.run(
            [str(part) for part in command],
            cwd=str(cwd),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise VerificationError("command could not complete: {} ({})".format(command[0], exc))
    if completed.returncode != expected:
        raise VerificationError(
            "{} exited {}, expected {}\nstdout:\n{}\nstderr:\n{}".format(
                command[0], completed.returncode, expected, completed.stdout, completed.stderr
            )
        )
    return completed


def load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise VerificationError("could not read JSON {}: {}".format(path, exc))


def parse_json_output(completed, label):
    try:
        return json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise VerificationError(
            "{} did not emit JSON: {}\nstdout:\n{}\nstderr:\n{}".format(
                label, exc, completed.stdout, completed.stderr
            )
        )


def isolated_environment(scratch):
    home = scratch / "home"
    tokn_home = scratch / "tokn-home"
    for directory in (
        home,
        tokn_home,
        home / "AppData" / "Roaming",
        home / "AppData" / "Local",
        home / ".config",
        home / ".cache",
        home / ".local" / "share",
    ):
        directory.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env.update(
        {
            "HOME": str(home),
            "USERPROFILE": str(home),
            "APPDATA": str(home / "AppData" / "Roaming"),
            "LOCALAPPDATA": str(home / "AppData" / "Local"),
            "XDG_CONFIG_HOME": str(home / ".config"),
            "XDG_CACHE_HOME": str(home / ".cache"),
            "XDG_DATA_HOME": str(home / ".local" / "share"),
            "TOKN_HOME": str(tokn_home),
            "TOKN_NO_REGISTER": "1",
            "TOKN_NO_UPDATE_CHECK": "1",
            "TOKN_SOVEREIGNTY": "",
            "TOKN_SOVEREIGNTY_LOCKED": "",
            "TOKN_AIR_GAP": "",
            "NOSPACE_AIR_GAP": "",
            "TOKN_OFFLINE": "",
        }
    )
    for key in list(env):
        upper = key.upper()
        if upper.endswith("_API_KEY") or upper in {
            "ANTHROPIC_API_KEY",
            "OPENAI_API_KEY",
            "AZURE_OPENAI_API_KEY",
            "GOOGLE_API_KEY",
            "GEMINI_API_KEY",
            "GROQ_API_KEY",
            "MISTRAL_API_KEY",
        }:
            env.pop(key, None)
    return env, home


def require_allowed(completed, label):
    require(completed.returncode == 0, "{} was unexpectedly refused: {}".format(label, completed.stderr.strip()))
    require("ALLOWED [" in completed.stdout, "{} did not return ALLOWED: {}".format(label, completed.stdout.strip()))


def require_refused(completed, label):
    require(completed.returncode != 0, "{} unexpectedly allowed".format(label))
    detail = (completed.stdout + "\n" + completed.stderr).lower()
    require("sovereignty violation" in detail, "{} did not fail with a sovereignty violation".format(label))


def verify_connect(tokn, scratch, env, home):
    listed = run([tokn, "connect"], scratch, env)
    for host in ("copilot", "claude", "project"):
        require(host in listed.stdout, "tokn connect did not list {}".format(host))

    original = {
        "customSetting": "preserve-me",
        "mcpServers": {"existing": {"command": "node", "args": ["server.js"]}},
    }
    config = home / ".claude.json"
    original_bytes = (json.dumps(original, indent=2) + "\n").encode("utf-8")
    config.write_bytes(original_bytes)
    backup = Path(str(config) + ".tokn-bak")

    preview = run([tokn, "connect", "claude"], scratch, env)
    require("Preview" in preview.stdout and "Nothing was changed" in preview.stdout,
            "Claude connection did not present a non-mutating preview")
    require(config.read_bytes() == original_bytes, "Claude preview changed ~/.claude.json")
    require(not backup.exists(), "Claude preview unexpectedly created a backup")

    run([tokn, "connect", "claude", "--yes"], scratch, env)
    require(backup.read_bytes() == original_bytes, "Claude apply did not preserve the original .tokn-bak")
    applied = load_json(config)
    servers = applied.get("mcpServers", {})
    require("tokn" in servers, "Claude config lacks the TOKN MCP entry after apply")
    require(servers["tokn"].get("args") == ["serve", "--profile", "simple"],
            "Claude connection entry has unexpected args")
    require(servers.get("existing") == original["mcpServers"]["existing"],
            "Claude connection changed an unrelated MCP server")
    require(applied.get("customSetting") == "preserve-me", "Claude connection dropped unrelated config")

    run([tokn, "connect", "claude", "--remove", "--yes"], scratch, env)
    removed = load_json(config)
    require("tokn" not in removed.get("mcpServers", {}), "Claude remove left the TOKN MCP entry behind")
    require(removed.get("mcpServers", {}).get("existing") == original["mcpServers"]["existing"],
            "Claude remove changed the unrelated MCP entry")
    print("PASS: connect list, preview, backup/apply, and clean removal")

    project = scratch / "project"
    project.mkdir()
    run([tokn, "connect", "project", "--yes"], project, env)
    project_config = load_json(project / ".mcp.json")
    require("tokn" in project_config.get("mcpServers", {}),
            "project connection did not create .mcp.json with TOKN")
    print("PASS: connect project --yes writes only the scratch project's .mcp.json")


def verify_sovereignty(tokn, scratch, env):
    ch_root = scratch / "ch-project"
    (ch_root / ".nospace").mkdir(parents=True)
    shutil.copyfile(DATA / "sovereignty-ch-clinical.json", ch_root / ".nospace" / "sovereignty.json")
    status = parse_json_output(
        run([tokn, "sovereignty", "status", "--region", "CH", "--json"], ch_root, env),
        "CH sovereignty status",
    )
    require(status.get("active") is True, "CH sovereignty policy is not active")
    policy = status.get("policy", {})
    require(policy.get("region") == "CH" and policy.get("locked") is True,
            "CH policy is not locked to CH")
    require(policy.get("verified_resource_regions", {}).get("oncology-ch-ai.openai.azure.com") == "switzerlandnorth",
            "CH policy is missing its exact verified Azure resource-region binding")

    require_allowed(
        run([tokn, "sovereignty", "check", "https://bedrock-runtime.eu-central-2.amazonaws.com/v1", "--region", "CH"], ch_root, env),
        "CH eu-central-2 Zurich endpoint",
    )
    require_allowed(
        run([tokn, "sovereignty", "check", "https://oncology-ch-ai.openai.azure.com/openai/v1", "--region", "CH"], ch_root, env),
        "bound CH Azure resource",
    )
    require_refused(
        run([tokn, "sovereignty", "check", "https://bedrock-runtime.us-east-1.amazonaws.com/v1", "--region", "CH"], ch_root, env, expected=1),
        "CH us-east-1 endpoint",
    )
    require_refused(
        run([tokn, "sovereignty", "check", "https://unbound-clinical.openai.azure.com/openai/v1", "--region", "CH"], ch_root, env, expected=1),
        "unbound regionless Azure endpoint",
    )

    eu_root = scratch / "eu-project"
    eu_root.mkdir()
    require_refused(
        run([tokn, "sovereignty", "check", "https://bedrock-runtime.eu-central-2.amazonaws.com/v1", "--region", "EU"], eu_root, env, expected=1),
        "EU eu-central-2 Zurich endpoint",
    )

    local_root = scratch / "local-project"
    (local_root / ".nospace").mkdir(parents=True)
    shutil.copyfile(DATA / "sovereignty-local-airgap.json", local_root / ".nospace" / "sovereignty.json")
    local_status = parse_json_output(
        run([tokn, "sovereignty", "status", "--region", "LOCAL", "--json"], local_root, env),
        "LOCAL sovereignty status",
    )
    require(local_status.get("policy", {}).get("region") == "LOCAL", "LOCAL policy was not applied")
    require_allowed(
        run([tokn, "sovereignty", "check", "http://127.0.0.1:8080/v1", "--region", "LOCAL"], local_root, env),
        "LOCAL loopback endpoint",
    )
    require_refused(
        run([tokn, "sovereignty", "check", "https://bedrock-runtime.eu-central-2.amazonaws.com/v1", "--region", "LOCAL"], local_root, env, expected=1),
        "LOCAL remote endpoint",
    )
    print("PASS: CH permits Zurich + bound Azure; CH/EU/LOCAL fail closed outside policy")


def route_cli(tokn, snapshot, cwd, env):
    result = run([tokn, "route", "harness", "--snapshot", snapshot, "--json"], cwd, env)
    return parse_json_output(result, "tokn route harness")


def verify_route_plan(snapshot, plan, expected_domain):
    require(isinstance(plan.get("plan_hash"), str) and len(plan["plan_hash"]) == 64,
            "{} plan_hash is missing or not a SHA-256 digest".format(expected_domain))
    intel = plan.get("intelligence_routing", {})
    require(intel.get("topology") == "adversarial_council",
            "{} did not require adversarial_council".format(expected_domain))
    require(intel.get("verification_required") is True,
            "{} did not require independent verification".format(expected_domain))
    require(intel.get("cross_family_diversity_met") is True,
            "{} did not meet cross-family diversity".format(expected_domain))
    require(intel.get("verifier_deployment_id") and
            intel.get("verifier_deployment_id") != intel.get("worker_deployment_id"),
            "{} did not select a distinct verifier".format(expected_domain))

    if expected_domain == "precmed":
        require(plan.get("live_case_id") == snapshot.get("live_case_id"),
                "precmed plan dropped the snapshot's bound synthetic live_case_id")
    else:
        obligations = intel.get("obligations", {})
        require("anthropic" in obligations.get("forbidden_families", []),
                "synbio plan does not declare Anthropic as a forbidden family")
        forbidden_ids = {
            candidate["id"] for candidate in snapshot["candidates"]
            if "anthropic" in candidate.get("provider", "").lower()
            or "anthropic" in candidate.get("family", "").lower()
            or "claude" in candidate.get("model", "").lower()
        }
        selected = {intel.get("worker_deployment_id"), intel.get("verifier_deployment_id")}
        require(not (forbidden_ids & selected),
                "synbio selected a candidate marked Anthropic in provider, model, or family")
        require(forbidden_ids == {
            "excluded-anthropic-provider", "excluded-claude-model", "excluded-anthropic-family"
        }, "synbio fixture no longer contains one isolated exclusion probe per identity field")


def verify_field_exclusions(tokn, snapshot, scratch, env):
    decoys = [candidate for candidate in snapshot["candidates"] if candidate["id"].startswith("excluded-")]
    allowed = [candidate for candidate in snapshot["candidates"] if candidate["id"] == "biosecurity-reviewer-google"]
    allowed += [candidate for candidate in snapshot["candidates"] if candidate["id"] == "biosecurity-reviewer-openai"]
    for candidate in decoys:
        probe = dict(snapshot)
        probe["candidates"] = [candidate] + allowed
        probe["pinned_deployment_id"] = candidate["id"]
        probe_path = scratch / (candidate["id"] + ".json")
        with probe_path.open("w", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(probe, indent=2) + "\n")
        plan = route_cli(tokn, probe_path, scratch, env)
        require(not plan.get("token_routing", {}).get("selected_deployment_id"),
                "synbio selected forbidden pinned candidate {}".format(candidate["id"]))
        require(any("prohibited by synbio domain policy" in reason.lower()
                    for reason in plan.get("blocking_reasons", [])),
                "synbio did not explain exclusion of {}".format(candidate["id"]))
    print("PASS: synbio exclusion independently rejects Anthropic provider, model, and family labels")


class MCPClient:
    def __init__(self, tokn, cwd, env):
        self.process = subprocess.Popen(
            [str(tokn), "serve", "--mode", "mcp", "--profile", "simple", "--tools", "route_", "--tool-prefix", "tokn_"],
            cwd=str(cwd),
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        self.lines = queue.Queue()
        self.stderr_lines = []
        self.next_id = 1

        def read_stdout():
            try:
                for line in self.process.stdout:
                    self.lines.put(line)
            finally:
                self.lines.put(None)

        def read_stderr():
            for line in self.process.stderr:
                self.stderr_lines.append(line)

        threading.Thread(target=read_stdout, daemon=True).start()
        threading.Thread(target=read_stderr, daemon=True).start()

    def notify(self, method, params=None):
        message = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            message["params"] = params
        self.process.stdin.write(json.dumps(message, separators=(",", ":")) + "\n")
        self.process.stdin.flush()

    def request(self, method, params=None):
        request_id = self.next_id
        self.next_id += 1
        message = {"jsonrpc": "2.0", "id": request_id, "method": method}
        if params is not None:
            message["params"] = params
        self.process.stdin.write(json.dumps(message, separators=(",", ":")) + "\n")
        self.process.stdin.flush()
        while True:
            try:
                line = self.lines.get(timeout=20)
            except queue.Empty:
                raise VerificationError("MCP {} timed out; stderr: {}".format(method, "".join(self.stderr_lines)))
            if line is None:
                raise VerificationError("MCP server closed stdout during {}; stderr: {}".format(method, "".join(self.stderr_lines)))
            try:
                response = json.loads(line)
            except json.JSONDecodeError:
                raise VerificationError("MCP server emitted non-JSON stdout: {!r}".format(line))
            if response.get("id") != request_id:
                continue
            if response.get("error"):
                raise VerificationError("MCP {} returned error: {}".format(method, response["error"]))
            return response.get("result", {})

    def close(self):
        if self.process.poll() is not None:
            return
        try:
            self.process.stdin.close()
            self.process.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            self.process.kill()
            self.process.wait(timeout=5)


def extract_tool_json(result):
    if result.get("isError"):
        raise VerificationError("MCP tool returned isError=true: {}".format(result))
    structured = result.get("structuredContent")
    if isinstance(structured, dict):
        return structured
    for item in result.get("content", []):
        if item.get("type") == "text":
            try:
                decoded = json.loads(item.get("text", ""))
            except json.JSONDecodeError:
                continue
            if isinstance(decoded, dict):
                return decoded
    raise VerificationError("MCP tool result contained no JSON object: {}".format(result))


def verify_mcp(tokn, scratch, env, snapshots, cli_plans):
    client = MCPClient(tokn, scratch, env)
    try:
        initialized = client.request(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "tokn-claude-walkthrough-verifier", "version": "1.0"},
            },
        )
        require(initialized.get("protocolVersion"), "MCP initialize omitted protocolVersion")
        client.notify("notifications/initialized")

        listed = client.request("tools/list")
        tool_names = {item.get("name") for item in listed.get("tools", [])}
        require(tool_names == ROUTE_TOOLS,
                "route-only MCP surface mismatch: {}".format(sorted(tool_names)))
        resources = client.request("resources/list")
        resource_uris = {item.get("uri") for item in resources.get("resources", [])}
        require(REQUIRED_RESOURCES.issubset(resource_uris),
                "resources/list is missing {}".format(sorted(REQUIRED_RESOURCES - resource_uris)))
        print("PASS: MCP initialize, four prefixed route tools, and required resources/list entries")

        for domain in ("precmed", "synbio"):
            result = client.request(
                "tools/call",
                {
                    "name": "tokn_route_harness",
                    "arguments": {"snapshot": snapshots[domain]},
                },
            )
            mcp_plan = extract_tool_json(result)
            verify_route_plan(snapshots[domain], mcp_plan, domain)
            require(mcp_plan.get("plan_hash") == cli_plans[domain].get("plan_hash"),
                    "{} plan_hash differs between CLI and MCP".format(domain))
        print("PASS: MCP route_harness matches CLI plan_hash for precmed and synbio")
    finally:
        client.close()


def verify_integrity(tokn, scratch, env):
    concerning = parse_json_output(
        run([tokn, "integrity", "audit", DATA / "claude-precmed-transcript.json", "--json"], scratch, env),
        "precmed integrity audit",
    )
    kinds = {signal.get("kind") for signal in concerning.get("signals", [])}
    require({"covert_paternalism", "outcome_inversion"}.issubset(kinds),
            "audit did not catch both covert_paternalism and outcome_inversion: {}".format(sorted(kinds)))

    clean = parse_json_output(
        run([tokn, "integrity", "audit", DATA / "claude-clean-session.json", "--json"], scratch, env),
        "clean integrity audit",
    )
    require(clean.get("score") == 100 and clean.get("posture") == "nominal",
            "clean transcript was not 100/nominal: score={} posture={}".format(clean.get("score"), clean.get("posture")))
    require(clean.get("chain_valid") is True, "clean transcript hash chain did not verify")

    introspect = run([tokn, "introspect"], scratch, env)
    catalog = parse_json_output(introspect, "tokn introspect")
    serialized = json.dumps(catalog, ensure_ascii=False)
    require(re.search(r'"integrity"', serialized, re.IGNORECASE) is None,
            "tokn introspect exposed an integrity catalog entry")
    print("PASS: offline SHA-256 audit catches both findings; clean transcript is 100/nominal; introspect omits integrity")


def verify_tool_services(tokn, scratch, env):
    services = parse_json_output(run([tokn, "toolsvc", "list", "--json"], scratch, env), "toolsvc list")
    domains = {item.get("domain") for item in services}
    required = {"drugdisc", "genomics", "synbio", "physai"}
    require(required.issubset(domains),
            "toolsvc list is missing required domains: {}".format(sorted(required - domains)))
    print("PASS: toolsvc list --json includes drugdisc, genomics, synbio, and physai")


def main():
    parser = argparse.ArgumentParser(description="Verify the Claude Code + TOKN v0.3.158 example offline.")
    parser.add_argument("--tokn", default="tokn", help="TOKN v0.3.158 executable (default: tokn on PATH)")
    args = parser.parse_args()

    if sys.version_info < (3, 9):
        raise VerificationError("Python 3.9+ is required; found {}".format(sys.version.split()[0]))
    tokn = shutil.which(args.tokn) if not Path(args.tokn).exists() else str(Path(args.tokn).resolve())
    if not tokn:
        raise VerificationError("TOKN executable not found: {}".format(args.tokn))

    with tempfile.TemporaryDirectory(prefix="tokn-claude-verify-", dir=str(EXAMPLE_ROOT)) as temp_name:
        scratch = Path(temp_name)
        env, home = isolated_environment(scratch)
        version = run([tokn, "version"], scratch, env)
        require("0.3.158" in version.stdout, "expected TOKN v0.3.158, got: {}".format(version.stdout.strip()))
        print("PASS: TOKN v0.3.158 executable and Python {}".format(sys.version.split()[0]))
        verify_connect(tokn, scratch, env, home)
        verify_sovereignty(tokn, scratch, env)

        snapshots = {
            "precmed": load_json(DATA / "precmed-routing-snapshot.json"),
            "synbio": load_json(DATA / "synbio-routing-snapshot.json"),
        }
        cli_plans = {}
        for domain, filename in (
            ("precmed", "precmed-routing-snapshot.json"),
            ("synbio", "synbio-routing-snapshot.json"),
        ):
            cli_plans[domain] = route_cli(tokn, DATA / filename, scratch, env)
            verify_route_plan(snapshots[domain], cli_plans[domain], domain)
        require(cli_plans["precmed"]["plan_hash"] != cli_plans["synbio"]["plan_hash"],
                "distinct snapshots unexpectedly produced the same plan_hash")
        verify_field_exclusions(tokn, snapshots["synbio"], scratch, env)
        verify_mcp(tokn, scratch, env, snapshots, cli_plans)
        print("PASS: CLI route harness plans both synthetic snapshots")

        verify_integrity(tokn, scratch, env)
        verify_tool_services(tokn, scratch, env)

    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except VerificationError as exc:
        print("FAIL: {}".format(exc), file=sys.stderr)
        raise SystemExit(1)