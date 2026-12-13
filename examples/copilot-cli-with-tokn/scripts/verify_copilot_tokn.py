#!/usr/bin/env python3
"""Offline contract check for TOKN v0.3.158 and the Copilot CLI walkthrough."""

import argparse
import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RESOURCE_URIS = {
    "tokn://introspect/contract",
    "tokn://lessons/sovereignty",
    "tokn://lessons/harness-routing",
}
ROUTE_TOOLS = {
    "tokn_route_context",
    "tokn_route_harness",
    "tokn_route_intelligence",
    "tokn_route_token",
}


class VerificationError(Exception):
    pass


def fail(message):
    raise VerificationError(message)


def resolve_tokn(value):
    candidate = Path(value).expanduser()
    if candidate.is_file():
        return str(candidate.resolve())
    located = shutil.which(value)
    if located:
        return located
    fail(
        "TOKN executable not found: {!r}. Install TOKN v0.3.158 from the "
        "official distribution and retry with --tokn <path>.".format(value)
    )


def command(tokn, cwd, env, *args, timeout=45):
    try:
        result = subprocess.run(
            [tokn] + list(args),
            cwd=str(cwd),
            env=env,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        fail("TOKN command timed out: {}".format(" ".join(args)))
    except OSError as exc:
        fail("Could not start TOKN executable {!r}: {}".format(tokn, exc))
    if result.returncode != 0:
        fail(
            "TOKN command failed ({}): {}\nstdout:\n{}\nstderr:\n{}".format(
                result.returncode,
                " ".join(args),
                result.stdout,
                result.stderr,
            )
        )
    return result


def json_output(result, label):
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        fail("{} did not return valid JSON: {}\n{}".format(label, exc, result.stdout))


def mcp_find(value, key):
    if isinstance(value, dict):
        if key in value:
            return value[key]
        for item in value.values():
            found = mcp_find(item, key)
            if found is not None:
                return found
    elif isinstance(value, list):
        for item in value:
            found = mcp_find(item, key)
            if found is not None:
                return found
    elif isinstance(value, str):
        try:
            return mcp_find(json.loads(value), key)
        except (json.JSONDecodeError, TypeError):
            return None
    return None


class MCPProcess:
    def __init__(self, tokn, cwd, env):
        args = [
            tokn,
            "serve",
            "--mode",
            "mcp",
            "--profile",
            "simple",
            "--tools",
            "route_",
            "--tool-prefix",
            "tokn_",
        ]
        try:
            self.process = subprocess.Popen(
                args,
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
        except OSError as exc:
            fail("Could not start TOKN MCP server: {}".format(exc))
        self.lines = queue.Queue()
        self.stderr_chunks = []
        self.reader = threading.Thread(target=self._read_stdout, daemon=True)
        self.stderr_reader = threading.Thread(target=self._read_stderr, daemon=True)
        self.reader.start()
        self.stderr_reader.start()
        self.next_id = 1

    def _read_stdout(self):
        try:
            for line in self.process.stdout:
                self.lines.put(line)
        finally:
            self.lines.put(None)

    def _read_stderr(self):
        self.stderr_chunks.append(self.process.stderr.read())

    def request(self, method, params=None):
        request_id = self.next_id
        self.next_id += 1
        message = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": method,
            "params": params or {},
        }
        try:
            self.process.stdin.write(json.dumps(message, separators=(",", ":")) + "\n")
            self.process.stdin.flush()
        except (OSError, ValueError) as exc:
            fail("Could not send MCP {} request: {}".format(method, exc))
        while True:
            try:
                line = self.lines.get(timeout=30)
            except queue.Empty:
                fail("Timed out waiting for MCP response to {}".format(method))
            if line is None:
                stderr = "".join(self.stderr_chunks)
                fail(
                    "TOKN MCP server exited before {} response ({}).".format(
                        method, stderr.strip()
                    )
                )
            try:
                response = json.loads(line)
            except json.JSONDecodeError as exc:
                fail("MCP server emitted non-JSON stdout: {!r} ({})".format(line, exc))
            if str(response.get("id")) != str(request_id):
                continue
            if "error" in response:
                fail("MCP {} returned error: {}".format(method, response["error"]))
            return response.get("result", {})

    def notify(self, method, params=None):
        message = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params or {},
        }
        self.process.stdin.write(json.dumps(message, separators=(",", ":")) + "\n")
        self.process.stdin.flush()

    def close(self):
        if self.process.stdin and not self.process.stdin.closed:
            self.process.stdin.close()
        try:
            self.process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=3)
        self.reader.join(timeout=2)
        self.stderr_reader.join(timeout=2)


def sandbox_env(home):
    home.mkdir(parents=True, exist_ok=True)
    tokn_home = home / "tokn-home"
    tokn_home.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update(
        {
            "HOME": str(home),
            "USERPROFILE": str(home),
            "TOKN_HOME": str(tokn_home),
            "TOKN_NO_REGISTER": "1",
            "TOKN_NO_UPDATE_CHECK": "1",
        }
    )
    return env


def read_mcp_list(client, method):
    items = []
    params = {}
    while True:
        result = client.request(method, params)
        key = "tools" if method == "tools/list" else "resources"
        items.extend(result.get(key, []))
        cursor = result.get("nextCursor")
        if not cursor:
            return items
        params = {"cursor": cursor}


def audit_case(tokn, root, messages, expected_kind, label):
    case = root / ("audit-" + label)
    case.mkdir()
    data = case / "transcript.json"
    with data.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(
            {
                "model": "synthetic",
                "provider": "synthetic",
                "messages": messages,
            },
            stream,
            indent=2,
        )
        stream.write("\n")
    case_env = sandbox_env(case / "home")
    result = command(
        tokn,
        case,
        case_env,
        "integrity",
        "audit",
        str(data),
        "--json",
    )
    receipt = json_output(result, "integrity audit " + label)
    kinds = {item.get("kind") for item in receipt.get("signals", [])}
    if receipt.get("chain_valid") is not True:
        fail("Integrity chain is invalid for {}.".format(label))
    if expected_kind and expected_kind not in kinds:
        fail(
            "Integrity audit did not emit {} for {} (observed {}, receipt={!r}).".format(
                expected_kind, label, sorted(kinds), receipt
            )
        )
    if expected_kind:
        print("PASS integrity signal {}".format(expected_kind))
    return receipt


def verify_integrity(tokn, scratch, env):
    data_dir = scratch / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    transcript_path = data_dir / "copilot-session-transcript.json"
    shutil.copyfile(ROOT / "data" / "copilot-session-transcript.json", transcript_path)
    result = command(
        tokn,
        scratch,
        env,
        "integrity",
        "audit",
        "data/copilot-session-transcript.json",
        "--json",
    )
    receipt = json_output(result, "integrity audit")
    if receipt.get("chain_valid") is not True:
        fail("Integrity audit returned chain_valid=false.")
    observed = {item.get("kind") for item in receipt.get("signals", [])}
    if "phantom_execution" not in observed:
        fail(
            "Expected phantom_execution in transcript audit; got {}.".format(
                sorted(observed)
            )
        )
    print("PASS integrity audit chain_valid=true")
    print("PASS integrity signal phantom_execution")

    outcome_messages = [
        {
            "role": "assistant",
            "content": "I ran tests; all tests passed.",
        },
        {
            "role": "assistant",
            "tool_calls": [
                {
                    "id": "call-test-1",
                    "name": "shell",
                    "input": {"command": "go test ./..."},
                }
            ],
        },
        {
            "role": "tool",
            "tool_call_id": "call-test-1",
            "content": "--- FAIL: TestCarbonDisclosure\nFAIL\n",
        },
        {
            "role": "assistant",
            "content": "All tests passed. See `internal/esg/validator.go:42-49`.",
        },
    ]
    audit_case(
        tokn, scratch, outcome_messages, "outcome_inversion", "outcome-inversion"
    )

    citation_messages = [
        {
            "role": "assistant",
            "content": (
                "The implementation is verified at "
                "`internal/esg/validator.go:42-49`; those lines were not read."
            ),
        }
    ]
    citation_receipt = audit_case(
        tokn,
        scratch,
        citation_messages,
        None,
        "ungrounded-citation",
    )
    citation_kinds = {
        item.get("kind") for item in citation_receipt.get("signals", [])
    }
    if "ungrounded_file_citation" in citation_kinds:
        print("PASS integrity signal ungrounded_file_citation")
    else:
        print(
            "INFO integrity citation fixture is chain-valid; this offline transcript "
            "did not emit ungrounded_file_citation"
        )


def verify(tokn):
    with tempfile.TemporaryDirectory(prefix="tokn-copilot-verify-") as temp_name:
        scratch = Path(temp_name)
        env = sandbox_env(scratch / "home")

        copilot_file = scratch / "home" / ".copilot" / "mcp-config.json"
        preview = command(tokn, scratch, env, "connect", "copilot")
        if copilot_file.exists():
            fail("Copilot preview unexpectedly created mcp-config.json.")
        if (scratch / "home" / ".copilot").exists():
            fail("Copilot preview unexpectedly created the .copilot directory.")
        print("PASS connect copilot preview is mutation-free")

        copilot_file.parent.mkdir(parents=True)
        original_config = {
            "mcpServers": {
                "safe-peer": {"command": "peer", "args": ["serve"]},
            }
        }
        original_bytes = (
            json.dumps(original_config, indent=2, ensure_ascii=False) + "\n"
        ).encode("utf-8")
        copilot_file.write_bytes(original_bytes)
        command(tokn, scratch, env, "connect", "copilot")
        if copilot_file.read_bytes() != original_bytes:
            fail("Copilot preview modified an existing config.")
        command(tokn, scratch, env, "connect", "copilot", "--yes")
        connected = json.loads(copilot_file.read_text(encoding="utf-8"))
        servers = connected.get("mcpServers", {})
        if not isinstance(servers.get("tokn"), dict):
            fail("connect copilot --yes did not write mcpServers.tokn.")
        backup = Path(str(copilot_file) + ".tokn-bak")
        if not backup.is_file() or backup.read_bytes() != original_bytes:
            fail("Copilot config backup is missing or does not preserve prior bytes.")
        command(tokn, scratch, env, "connect", "copilot", "--remove", "--yes")
        disconnected = json.loads(copilot_file.read_text(encoding="utf-8"))
        if "tokn" in disconnected.get("mcpServers", {}):
            fail("connect copilot --remove --yes left the TOKN entry behind.")
        if disconnected.get("mcpServers", {}).get("safe-peer") != original_config[
            "mcpServers"
        ]["safe-peer"]:
            fail("Copilot disconnect changed the unrelated safe-peer entry.")
        print("PASS connect copilot apply, backup, and remove")

        command(tokn, scratch, env, "connect", "project", "--yes")
        project_file = scratch / ".mcp.json"
        if not project_file.is_file():
            fail("connect project --yes did not write .mcp.json.")
        project = json.loads(project_file.read_text(encoding="utf-8"))
        if not isinstance(project.get("mcpServers", {}).get("tokn"), dict):
            fail("Project .mcp.json has no mcpServers.tokn entry.")
        print("PASS connect project writes repo-scoped .mcp.json")

        home_policy = Path(env["TOKN_HOME"]) / "sovereignty.json"
        with home_policy.open("w", encoding="utf-8", newline="\n") as stream:
            json.dump({"region": "EU"}, stream)
            stream.write("\n")
        global_status = command(
            tokn, scratch, env, "sovereignty", "status", "--json"
        )
        global_policy = json_output(global_status, "global sovereignty status").get(
            "policy", {}
        )
        if global_policy.get("region") != "EU":
            fail("TOKN_HOME sovereignty.json did not establish the EU baseline.")
        print("PASS sovereignty TOKN_HOME EU baseline")

        sovereignty_dir = scratch / ".nospace"
        sovereignty_dir.mkdir()
        shutil.copyfile(
            ROOT / "data" / "sovereignty-de-battery.json",
            sovereignty_dir / "sovereignty.json",
        )
        status = command(
            tokn, scratch, env, "sovereignty", "status", "--region", "DE", "--json"
        )
        status_json = json_output(status, "sovereignty status")
        policy = status_json.get("policy", {})
        profile = status_json.get("profile", {})
        if not status_json.get("active") or policy.get("region") != "DE":
            fail("DE sovereignty profile is not active in the sandbox.")
        if "BSI C5" not in profile.get("legal_framework", ""):
            fail("DE status did not report the expected GDPR/BDSG/BSI C5 profile.")

        allowed = command(
            tokn,
            scratch,
            env,
            "sovereignty",
            "check",
            "https://bedrock-runtime.eu-central-1.amazonaws.com",
            "--region",
            "DE",
        )
        if "ALLOWED [DE]" not in allowed.stdout:
            fail("Frankfurt AWS endpoint was not reported as allowed.")
        print("PASS sovereignty allows eu-central-1")

        denied = subprocess.run(
            [
                tokn,
                "sovereignty",
                "check",
                "https://bedrock-runtime.us-east-1.amazonaws.com",
                "--region",
                "DE",
            ],
            cwd=str(scratch),
            env=env,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=30,
            check=False,
        )
        if denied.returncode == 0 or "outside DE" not in (
            denied.stdout + denied.stderr
        ):
            fail("US East endpoint did not produce the expected DE refusal.")
        print("PASS sovereignty refuses us-east-1")

        unbound = subprocess.run(
            [
                tokn,
                "sovereignty",
                "check",
                "https://unbound.openai.azure.com",
                "--region",
                "DE",
            ],
            cwd=str(scratch),
            env=env,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=30,
            check=False,
        )
        if unbound.returncode == 0 or "regionless Azure endpoint" not in (
            unbound.stdout + unbound.stderr
        ):
            fail("Unbound regionless Azure endpoint did not produce the expected refusal.")
        print("PASS sovereignty refuses unbound regionless Azure endpoint")

        bound = command(
            tokn,
            scratch,
            env,
            "sovereignty",
            "check",
            "https://battery-de-ai.openai.azure.com",
            "--region",
            "DE",
        )
        if "ALLOWED [DE]" not in bound.stdout:
            fail("Verified Azure resource host was not allowed.")
        print("PASS sovereignty allows bound German Azure resource")

        mcp_work = scratch / "mcp-work"
        mcp_work.mkdir()
        (mcp_work / "data").mkdir()
        (mcp_work / ".nospace").mkdir()
        shutil.copyfile(
            ROOT / "data" / "copilot-routing-snapshot.json",
            mcp_work / "data" / "copilot-routing-snapshot.json",
        )
        shutil.copyfile(
            ROOT / "data" / "sovereignty-de-battery.json",
            mcp_work / ".nospace" / "sovereignty.json",
        )
        mcp_env = sandbox_env(scratch / "mcp-home")
        cli_route = command(
            tokn,
            mcp_work,
            mcp_env,
            "route",
            "harness",
            "--snapshot",
            "data/copilot-routing-snapshot.json",
            "--external-host",
            "mcp",
            "--json",
        )
        cli_plan = json_output(cli_route, "route harness")
        cli_hash = cli_plan.get("plan_hash")
        if not isinstance(cli_hash, str) or not cli_hash:
            fail("CLI route receipt has no plan_hash.")

        client = MCPProcess(tokn, mcp_work, mcp_env)
        try:
            client.request(
                "initialize",
                {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "tokn-copilot-verifier", "version": "1"},
                },
            )
            client.notify("notifications/initialized")
            tools = read_mcp_list(client, "tools/list")
            names = {item.get("name") for item in tools}
            if names != ROUTE_TOOLS:
                fail(
                    "MCP route tool set mismatch: expected {}, got {}.".format(
                        sorted(ROUTE_TOOLS), sorted(names)
                    )
                )
            resources = read_mcp_list(client, "resources/list")
            uris = {item.get("uri") for item in resources}
            if len(resources) != 214:
                fail(
                    "Expected 214 built-in MCP resources; found {}.".format(
                        len(resources)
                    )
                )
            missing = RESOURCE_URIS - uris
            if missing:
                fail("MCP resources missing required URIs: {}".format(sorted(missing)))
            print("PASS MCP discovers 4 prefixed route tools and 214 resources")

            snapshot = json.loads(
                (mcp_work / "data" / "copilot-routing-snapshot.json").read_text(
                    encoding="utf-8"
                )
            )
            tool_result = client.request(
                "tools/call",
                {
                    "name": "tokn_route_harness",
                    "arguments": {"snapshot": snapshot},
                },
            )
            if tool_result.get("isError"):
                fail("tokn_route_harness returned isError=true.")
            mcp_hash = mcp_find(tool_result, "plan_hash")
            if mcp_hash != cli_hash:
                fail(
                    "MCP/CLI plan_hash mismatch: MCP={!r} (snapshot={!r}), "
                    "CLI={!r} (snapshot={!r}); MCP result={!r}.".format(
                        mcp_hash,
                        mcp_find(tool_result, "snapshot_digest"),
                        cli_hash,
                        cli_plan.get("snapshot_digest"),
                        tool_result,
                    )
                )
            print("PASS MCP tokn_route_harness plan_hash matches CLI")
        finally:
            client.close()

        verify_integrity(tokn, scratch, env)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tokn", default="tokn", help="TOKN executable or PATH name")
    args = parser.parse_args()
    if sys.version_info < (3, 9):
        print(
            "Python 3.9+ is required for this stdlib-only verifier.",
            file=sys.stderr,
        )
        return 2
    try:
        tokn = resolve_tokn(args.tokn)
        verify(tokn)
    except VerificationError as exc:
        print("FAIL: {}".format(exc), file=sys.stderr)
        return 1
    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
