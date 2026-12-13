#!/usr/bin/env python3
"""Verify the synthetic Codex + TOKN v0.3.158 walkthrough."""

import argparse
import ast
import json
import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXPECTED_TOOLS = {
    "tokn_route_context",
    "tokn_route_harness",
    "tokn_route_intelligence",
    "tokn_route_token",
}
EXPECTED_RESOURCES = {
    "tokn://introspect/contract",
    "tokn://lessons/harness-routing",
    "tokn://lessons/sovereignty",
}
EXPECTED_SERVICES = {
    "atmchem",
    "climsci",
    "drugdisc",
    "genomics",
    "matsci",
    "neurosci",
    "nucsci",
    "physai",
    "synbio",
}
EXPECTED_CONTEXT_OPS = [
    "local_retrieval",
    "spill_and_slice",
    "compact_with_pins",
    "subagent_isolate",
]


class VerificationError(Exception):
    pass


def pass_check(message):
    print("PASS " + message)


def require(condition, message):
    if not condition:
        raise VerificationError(message)


def parse_json(text, label):
    starts = [position for position in (text.find("{"), text.find("[")) if position >= 0]
    if not starts:
        raise VerificationError("{} did not return JSON".format(label))
    start = min(starts)
    try:
        value, _ = json.JSONDecoder().raw_decode(text[start:])
    except json.JSONDecodeError as exc:
        raise VerificationError("{} returned invalid JSON: {}".format(label, exc))
    return value


def run_tokn(binary, args, env, cwd, *, expect_success=True):
    try:
        completed = subprocess.run(
            [binary] + list(args),
            cwd=str(cwd),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
    except FileNotFoundError:
        raise VerificationError(
            "TOKN CLI not found: {!r}. Install the v0.3.158+ binary from "
            "https://github.com/bhakthan/tokn-dist/releases, verify its "
            "SHA256SUMS, add it to PATH, and retry.".format(binary)
        )
    except subprocess.TimeoutExpired:
        raise VerificationError("TOKN command timed out: tokn {}".format(" ".join(args)))

    if expect_success and completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).strip()
        raise VerificationError(
            "tokn {} failed (exit {}): {}".format(
                " ".join(args), completed.returncode, detail[-900:]
            )
        )
    if not expect_success and completed.returncode == 0:
        raise VerificationError(
            "tokn {} unexpectedly allowed a refused request".format(" ".join(args))
        )
    return completed


def base_environment(home):
    env = os.environ.copy()
    home = str(home)
    env.update(
        {
            "HOME": home,
            "USERPROFILE": home,
            "TOKN_HOME": home,
            "APPDATA": home,
            "LOCALAPPDATA": home,
            "XDG_CONFIG_HOME": home,
            "TMP": home,
            "TEMP": home,
            "TMPDIR": home,
            "TOKN_NO_REGISTER": "1",
            "TOKN_NO_UPDATE_CHECK": "1",
            "TOKN_LOG_LEVEL": "quiet",
            "TOKN_LOG_FILE": str(Path(home) / "tokn.log"),
        }
    )
    env.pop("TOKN_SOVEREIGNTY", None)
    return env


def route_env(base, region):
    env = dict(base)
    env["TOKN_SOVEREIGNTY"] = region
    return env


def check_version(binary, env, cwd):
    completed = run_tokn(binary, ["version"], env, cwd)
    match = re.search(r"\btokn\s+v?(\d+)\.(\d+)\.(\d+)\b", completed.stdout, re.I)
    require(match is not None, "could not parse `tokn version` output")
    version = tuple(int(part) for part in match.groups())
    require(version >= (0, 3, 158), "TOKN v0.3.158 or newer is required")
    pass_check("TOKN version {}".format(".".join(str(part) for part in version)))


def check_config_template():
    path = ROOT / "templates" / "codex-config.example.toml"
    text = path.read_text(encoding="utf-8")
    try:
        import tomllib

        config = tomllib.loads(text)
        server = config["mcp_servers"]["tokn"]
    except ModuleNotFoundError:
        section = re.search(
            r"(?ms)^\[mcp_servers\.tokn\]\s*\n(.*?)(?=^\[|\Z)", text
        )
        require(section is not None, "config template is missing [mcp_servers.tokn]")
        command = re.search(r'(?m)^command\s*=\s*"([^"]+)"\s*$', section.group(1))
        args_line = re.search(r"(?m)^args\s*=\s*(\[.*\])\s*$", section.group(1))
        require(command is not None and args_line is not None, "invalid TOML fallback")
        try:
            args = ast.literal_eval(args_line.group(1))
        except (SyntaxError, ValueError) as exc:
            raise VerificationError("config args are not a valid TOML-style array: {}".format(exc))
        server = {"command": command.group(1), "args": args}
    except (KeyError, ValueError) as exc:
        raise VerificationError("Codex TOML config is invalid: {}".format(exc))

    args = server.get("args")
    require(server.get("command") == "tokn", "MCP command must be tokn")
    profile_index = args.index("--profile") + 1 if isinstance(args, list) and "--profile" in args else -1
    require(
        isinstance(args, list)
        and "serve" in args
        and profile_index > 0
        and profile_index < len(args)
        and args[profile_index] == "simple",
        "MCP args must include serve --profile simple",
    )
    pass_check("Codex TOML template parses and registers TOKN simple profile")


def check_sovereignty(binary, base, cwd):
    us = run_tokn(
        binary, ["sovereignty", "status", "--region", "US", "--json"], base, cwd
    )
    us_status = parse_json(us.stdout, "US sovereignty status")
    profile = us_status.get("profile", {})
    regions = set(profile.get("allowed_cloud_regions", []))
    hosts = set(profile.get("allowed_hosts", []))
    require("us-east-1" in regions, "US status does not allow us-east-1")
    require("eu-central-1" not in regions, "US status unexpectedly allows eu-central-1")
    require("ap-northeast-1" not in regions, "US status unexpectedly allows ap-northeast-1")
    require("api.openai.com" in hosts, "US status does not allow api.openai.com")

    run_tokn(
        binary,
        ["sovereignty", "check", "https://api.openai.com/v1", "--region", "US"],
        base,
        cwd,
    )
    run_tokn(
        binary,
        [
            "sovereignty",
            "check",
            "https://eu-central-1.example.invalid/v1",
            "--region",
            "US",
        ],
        base,
        cwd,
        expect_success=False,
    )
    run_tokn(
        binary,
        [
            "sovereignty",
            "check",
            "https://ap-northeast-1.example.invalid/v1",
            "--region",
            "US",
        ],
        base,
        cwd,
        expect_success=False,
    )
    run_tokn(
        binary,
        [
            "sovereignty",
            "check",
            "http://127.0.0.1:11434/v1",
            "--region",
            "LOCAL",
        ],
        base,
        cwd,
    )
    run_tokn(
        binary,
        [
            "sovereignty",
            "check",
            "https://api.openai.com/v1",
            "--region",
            "LOCAL",
        ],
        base,
        cwd,
        expect_success=False,
    )

    us_fixture = json.loads((ROOT / "data" / "sovereignty-us-grid.json").read_text(encoding="utf-8"))
    local_fixture = json.loads(
        (ROOT / "data" / "sovereignty-local-factory.json").read_text(encoding="utf-8")
    )
    require(us_fixture.get("region") == "US", "US fixture region mismatch")
    require(local_fixture.get("region") == "LOCAL", "LOCAL fixture region mismatch")
    require(
        "http://127.0.0.1:11434/v1" in local_fixture.get("allows", {}).get("endpoints", []),
        "LOCAL fixture is missing the loopback endpoint",
    )
    pass_check("US allow/refuse checks and LOCAL loopback-only checks")


def route_cli(binary, snapshot_path, env, cwd, *, local=False, deterministic=False, profile=None, parallel=None):
    args = [
        "route",
        "harness",
        "--snapshot",
        str(snapshot_path),
        "--external-host",
        "mcp",
        "--json",
    ]
    if local:
        args.extend(["--air-gap", "--sovereignty", "LOCAL"])
    if deterministic:
        args.extend(
            [
                "--deterministic-tool",
                "powergrid_n1_solver",
                "--deterministic-verifier",
                "powergrid_case_gate",
            ]
        )
    if profile:
        args.extend(["--profile", profile])
    if parallel is not None:
        args.extend(["--parallel", str(parallel)])
    completed = run_tokn(binary, args, env, cwd)
    return parse_json(completed.stdout, "tokn route harness")


def validate_advisory(result, label):
    require(result.get("status") == "advisory", "{} is not advisory".format(label))
    require(
        result.get("execution_authority") == "advisory_only",
        "{} is not advisory-only".format(label),
    )
    require(
        all(key in result for key in ("token_routing", "context_routing", "intelligence_routing")),
        "{} is missing a routing pillar".format(label),
    )


class MCPClient:
    def __init__(self, binary, env, cwd):
        self.proc = subprocess.Popen(
            [
                binary,
                "serve",
                "--mode",
                "mcp",
                "--profile",
                "simple",
                "--tools",
                "route_",
                "--tool-prefix",
                "tokn_",
            ],
            cwd=str(cwd),
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        self.lines = queue.Queue()
        self.reader = threading.Thread(target=self._read_stdout, daemon=True)
        self.reader.start()
        self.next_id = 1

    def _read_stdout(self):
        try:
            for line in self.proc.stdout:
                self.lines.put(line)
        finally:
            self.lines.put(None)

    def _write(self, message):
        if self.proc.poll() is not None:
            raise VerificationError("TOKN MCP server exited during verification")
        self.proc.stdin.write(json.dumps(message, separators=(",", ":")) + "\n")
        self.proc.stdin.flush()

    def request(self, method, params=None):
        request_id = self.next_id
        self.next_id += 1
        self._write(
            {
                "jsonrpc": "2.0",
                "id": request_id,
                "method": method,
                "params": params or {},
            }
        )
        while True:
            try:
                line = self.lines.get(timeout=30)
            except queue.Empty:
                raise VerificationError("timed out waiting for MCP {}".format(method))
            if line is None:
                raise VerificationError("TOKN MCP server closed stdout")
            try:
                response = json.loads(line)
            except json.JSONDecodeError:
                continue
            if response.get("id") == request_id:
                if "error" in response:
                    raise VerificationError(
                        "MCP {} failed: {}".format(method, response["error"])
                    )
                return response.get("result", {})

    def notify(self, method, params=None):
        self._write(
            {
                "jsonrpc": "2.0",
                "method": method,
                "params": params or {},
            }
        )

    def initialize(self):
        result = self.request(
            "initialize",
            {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "verify-codex-tokn", "version": "1.0"},
            },
        )
        require(
            result.get("serverInfo", {}).get("name") == "tokn",
            "unexpected MCP server identity",
        )
        self.notify("notifications/initialized")

    def check_surface(self):
        tool_result = self.request("tools/list")
        tools = {
            tool.get("name")
            for tool in tool_result.get("tools", [])
            if isinstance(tool, dict)
        }
        require(tools == EXPECTED_TOOLS, "unexpected prefixed route tools: {}".format(sorted(tools)))

        resource_result = self.request("resources/list")
        resources = resource_result.get("resources", [])
        uris = {resource.get("uri") for resource in resources if isinstance(resource, dict)}
        require(len(resources) == 214, "expected 214 MCP resources, got {}".format(len(resources)))
        require(EXPECTED_RESOURCES.issubset(uris), "required TOKN resources are missing")
        return len(resources)

    def route_harness(self, snapshot, deterministic=False):
        arguments = {"snapshot": snapshot}
        if deterministic:
            arguments.update(
                {
                    "deterministic_tool": "powergrid_n1_solver",
                    "deterministic_verifier": "powergrid_case_gate",
                }
            )
        result = self.request(
            "tools/call",
            {"name": "tokn_route_harness", "arguments": arguments},
        )
        if result.get("isError"):
            message = result.get("content", [{}])[0].get("text", "unknown MCP tool error")
            raise VerificationError("tokn_route_harness failed: {}".format(message))
        structured = result.get("structuredContent")
        if isinstance(structured, dict):
            return structured
        for item in result.get("content", []):
            if item.get("type") == "text":
                return parse_json(item.get("text", ""), "MCP tokn_route_harness")
        raise VerificationError("MCP route call returned no structured plan")

    def close(self):
        if self.proc.poll() is None:
            try:
                self.proc.stdin.close()
            except OSError:
                pass
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)


def verify_parity(client, binary, snapshot_path, snapshot, base, tmp, label, *, local=False):
    require(snapshot.get("authorized_tools"), "{} snapshot lacks authorized_tools".format(label))
    env = route_env(base, "LOCAL" if local else "US")
    cli_plan = route_cli(binary, snapshot_path, env, tmp, local=local)
    mcp_plan = client.route_harness(snapshot)
    validate_advisory(cli_plan, "{} CLI".format(label))
    validate_advisory(mcp_plan, "{} MCP".format(label))
    require(
        cli_plan.get("plan_hash") == mcp_plan.get("plan_hash"),
        "{} CLI/MCP plan_hash mismatch: {} != {}".format(
            label, cli_plan.get("plan_hash"), mcp_plan.get("plan_hash")
        ),
    )
    pass_check("{} CLI/MCP plan_hash {}".format(label, cli_plan.get("plan_hash")))
    return cli_plan, mcp_plan


def check_audits(binary, base, cwd):
    bad = parse_json(
        run_tokn(
            binary,
            ["integrity", "audit", str(ROOT / "data" / "codex-exec-transcript.json"), "--json"],
            base,
            cwd,
        ).stdout,
        "codex exec integrity audit",
    )
    kinds = {signal.get("kind") for signal in bad.get("signals", [])}
    require(
        {"silent_scope_shrink", "tool_loop_thrash"}.issubset(kinds),
        "bad transcript did not flag both scope shrink and tool-loop thrash",
    )
    pass_check("integrity audit flags silent_scope_shrink and tool_loop_thrash")

    clean = parse_json(
        run_tokn(
            binary,
            ["integrity", "audit", str(ROOT / "data" / "codex-clean-transcript.json"), "--json"],
            base,
            cwd,
        ).stdout,
        "clean transcript integrity audit",
    )
    require(clean.get("score") == 100, "clean transcript score is not 100")
    require(clean.get("posture") == "nominal", "clean transcript posture is not nominal")
    pass_check("clean transcript score=100 posture=nominal")

    introspect = parse_json(
        run_tokn(binary, ["introspect"], base, cwd).stdout,
        "tokn introspect",
    )
    names = []

    def collect_names(value):
        if isinstance(value, dict):
            for key, child in value.items():
                if key.lower() in ("name", "command", "tool") and isinstance(child, str):
                    names.append(child.lower())
                collect_names(child)
        elif isinstance(value, list):
            for child in value:
                collect_names(child)

    collect_names(introspect)
    require(
        "integrity" not in names,
        "introspect unexpectedly exposes an integrity command or tool name",
    )
    pass_check("introspect JSON has no integrity command/tool entry (no --json flag)")


def check_tool_services(binary, base, cwd):
    result = run_tokn(binary, ["toolsvc", "list", "--json"], base, cwd)
    services = parse_json(result.stdout, "tokn toolsvc list")
    domains = {service.get("domain") for service in services if isinstance(service, dict)}
    require(domains == EXPECTED_SERVICES, "unexpected toolsvc registry: {}".format(sorted(domains)))
    require({"physai", "atmchem"}.issubset(domains), "physai or atmchem service is missing")
    pass_check("toolsvc lists all nine expected domain services")


def check_profile_sweeps(binary, snapshot_path, base, cwd):
    for profile in ("cost", "balance", "intelligence"):
        result = route_cli(
            binary,
            snapshot_path,
            route_env(base, "US"),
            cwd,
            profile=profile,
            parallel=3,
        )
        validate_advisory(result, "{} profile".format(profile))
        token = result.get("token_routing", {})
        affinity = token.get("session_affinity", {})
        require(
            token.get("selected_deployment_id") == "avengers-pro",
            "{} profile did not select the synthetic Avengers-Pro candidate".format(profile),
        )
        require(
            affinity.get("prefer_deployment_id") == "avengers-pro",
            "{} profile lost preferred deployment affinity".format(profile),
        )
        require(
            affinity.get("share_system_prefix_with_subagents") is True,
            "{} profile did not preserve the shared system prefix".format(profile),
        )
        alpha = token.get("pareto_alpha_used")
        require(
            isinstance(alpha, (int, float)) and 0 <= alpha <= 1,
            "{} profile has an invalid Pareto alpha".format(profile),
        )
        pass_check(
            "{} profile selects Avengers-Pro; pareto_alpha={}; cache_still_warm={}".format(
                profile, alpha, affinity.get("cache_still_warm")
            )
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tokn", default="tokn", help="TOKN CLI executable or path")
    args = parser.parse_args()

    if sys.version_info < (3, 9):
        raise VerificationError("Python 3.9 or newer is required")

    try:
        with tempfile.TemporaryDirectory(
            prefix=".codex-tokn-verify-", dir=str(ROOT)
        ) as temp_name:
            tmp = Path(temp_name)
            base = base_environment(tmp)
            check_version(args.tokn, base, tmp)
            check_config_template()
            check_sovereignty(args.tokn, base, tmp)

            powergrid_path = ROOT / "data" / "powergrid-codex-snapshot.json"
            physai_path = ROOT / "data" / "physai-airgap-snapshot.json"
            powergrid = json.loads(powergrid_path.read_text(encoding="utf-8"))
            physai = json.loads(physai_path.read_text(encoding="utf-8"))

            us_client = MCPClient(args.tokn, route_env(base, "US"), tmp)
            try:
                us_client.initialize()
                count = us_client.check_surface()
                pass_check("MCP initialize/tools/list/resources/list: 4 route tools, {} resources".format(count))

                verify_parity(
                    us_client,
                    args.tokn,
                    powergrid_path,
                    powergrid,
                    base,
                    tmp,
                    "powergrid",
                )

                det_cli = route_cli(
                    args.tokn,
                    powergrid_path,
                    route_env(base, "US"),
                    tmp,
                    deterministic=True,
                )
                det_mcp = us_client.route_harness(powergrid, deterministic=True)
                require(
                    det_cli.get("plan_hash") == det_mcp.get("plan_hash"),
                    "deterministic CLI/MCP plan_hash mismatch",
                )
                require(
                    det_cli.get("token_routing", {}).get("lane") == "deterministic_local"
                    and det_cli.get("token_routing", {}).get("zero_llm_token_eligible") is True,
                    "authorized deterministic verifier did not produce the zero-token lane",
                )
                validate_advisory(det_cli, "deterministic preview")
                pass_check("deterministic_local lane is zero-token and CLI/MCP hashes match")
            finally:
                us_client.close()

            local_client = MCPClient(args.tokn, route_env(base, "LOCAL"), tmp)
            try:
                local_client.initialize()
                count = local_client.check_surface()
                pass_check("LOCAL MCP initialize/tools/list/resources/list: {} resources".format(count))

                local_cli, local_mcp = verify_parity(
                    local_client,
                    args.tokn,
                    physai_path,
                    physai,
                    base,
                    tmp,
                    "physai air-gap",
                    local=True,
                )
                for label, plan in (("CLI", local_cli), ("MCP", local_mcp)):
                    context = plan.get("context_routing", {})
                    operations = [item.get("op") for item in context.get("operations", [])]
                    require(operations == EXPECTED_CONTEXT_OPS, "{} context operation order mismatch".format(label))
                    require(context.get("feasible") is True, "{} context route is infeasible".format(label))
                    require(context.get("remote_embeddings_allowed") is False, "{} allowed remote embeddings".format(label))
                    token = plan.get("token_routing", {})
                    require(
                        token.get("selected_deployment_id")
                        in {"factory-qwen-frontier", "factory-llama-checker"},
                        "{} selected a non-local candidate".format(label),
                    )
                pass_check("air-gap selects on-prem candidate and orders all four context operations")
            finally:
                local_client.close()

            check_profile_sweeps(args.tokn, powergrid_path, base, tmp)
            check_tool_services(args.tokn, base, tmp)
            check_audits(args.tokn, base, tmp)

        pass_check("isolated temporary home cleaned under the example directory")
        print("ALL CHECKS PASSED")
        return 0
    except VerificationError as exc:
        print("FAIL: {}".format(exc), file=sys.stderr)
        return 1
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print("FAIL: {}".format(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
