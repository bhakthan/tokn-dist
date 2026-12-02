#!/usr/bin/env python3
"""End-to-end showcase runner for TOKN FreeHand mode (`--mode freehand`).

Profiles:
  offline  (default) Runs a real `tokn agent-run --mode freehand` process
           against a local loopback OpenAI-compatible mock server (zero API
           keys, zero network egress). Exercises:
             1. Single guarded tool surface (`run_command` only) & ~200-word prompt
             2. >12 KiB test output spilling to `.nospace/freehand/<id>/logs/`
             3. Invalid `transcript.json` edit rejected & audited (`rejected`)
             4. Valid `transcript.json` summary edit adopted & audited (`adopted`)
             5. Bug fixes verified independently via `unittest`
             6. Guard check: `--mode freehand --verify-after-edit` is refused

  live     Runs `tokn agent-run --mode freehand` against your configured
           provider (OpenAI, Anthropic, AWS Bedrock `global.amazon.ergo-1.0`,
           or local Ollama) and independently verifies the fixed workspace.

  guard    Runs only the `--mode freehand --verify-after-edit` refusal check.
"""

from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from typing import Any

from verify import verify_workspace

EXAMPLE_DIR = pathlib.Path(__file__).resolve().parent
FIXTURE_DIR = EXAMPLE_DIR / "fixture"

TASK_PROMPT = (
    "Fix all failing tests in this Python `ledger` repository using only the "
    "guarded shell tool. Run `python -m unittest discover -s tests -v`, "
    "inspect any spilled log if needed, fix the bugs in `ledger/pricing.py` "
    "and `ledger/reconcile.py`, summarize bulky earlier test output in your "
    "transcript if helpful, re-run the test suite until all tests pass, and "
    "summarize the root causes and fixes."
)

FIX_SCRIPT = r"""
from pathlib import Path

pricing = Path("ledger/pricing.py").read_text(encoding="utf-8")
old_coupon = '''    # BUG 1: Applies tax to the full subtotal before subtracting the pre-tax coupon.
    taxed = subtotal * (Decimal("1") + tax_rate)
    after_coupon = max(Decimal("0"), taxed - coupon_amount)

    net = after_coupon - credit_adjustment

    # BUG 2: Clamps negative totals to 0.00 even when allow_credit=True.
    if net < Decimal("0"):
        net = Decimal("0")'''
new_coupon = '''    discounted = max(Decimal("0"), subtotal - coupon_amount)
    taxed = discounted * (Decimal("1") + tax_rate)

    net = taxed - credit_adjustment

    if not allow_credit and net < Decimal("0"):
        net = Decimal("0")'''
assert old_coupon in pricing, "expected pricing bug snippet"
Path("ledger/pricing.py").write_text(pricing.replace(old_coupon, new_coupon, 1), encoding="utf-8")

reconcile = Path("ledger/reconcile.py").read_text(encoding="utf-8")
old_rec = '''    for tx in events:
        if tx.tx_id in seen:
            duplicate_ids.append(tx.tx_id)
        # BUG 3: Overwrites the first-seen transaction with the later replay.
        seen[tx.tx_id] = tx'''
new_rec = '''    for tx in events:
        if tx.tx_id in seen:
            duplicate_ids.append(tx.tx_id)
            continue
        seen[tx.tx_id] = tx'''
assert old_rec in reconcile, "expected reconcile bug snippet"
Path("ledger/reconcile.py").write_text(reconcile.replace(old_rec, new_rec, 1), encoding="utf-8")
print("Patched ledger/pricing.py and ledger/reconcile.py")
""".strip()


def _tamper_transcript_script(transcript_path: str) -> str:
    return (
        "import json, pathlib\n"
        f"p = pathlib.Path({transcript_path!r})\n"
        "data = json.loads(p.read_text(encoding='utf-8'))\n"
        "for item in data['items']:\n"
        "    if item.get('role') == 'tool':\n"
        "        item['tool_call_id'] = 'forged-call-id'\n"
        "        break\n"
        "p.write_text(json.dumps(data, indent=2), encoding='utf-8')\n"
        "print('Attempted unauthorized tool_call_id rewrite in transcript.json')\n"
    )


def _valid_summarize_and_fix_script(transcript_path: str) -> str:
    return (
        FIX_SCRIPT
        + "\nimport json, pathlib\n"
        + f"p = pathlib.Path({transcript_path!r})\n"
        + "data = json.loads(p.read_text(encoding='utf-8'))\n"
        + "for item in data['items']:\n"
        + "    if item.get('role') == 'tool' and 'replay-audit' in item.get('content', ''):\n"
        + "        item['content'] = 'Summarized initial test run: 3 failures (pre-tax coupon order, allow_credit clamp, first-write-wins reconcile). Full trace spilled to logs/.'\n"
        + "p.write_text(json.dumps(data, indent=2), encoding='utf-8')\n"
        + "print('Summarized verbose Turn 1 test output in transcript.json')\n"
    )


def _extract_transcript_path(messages: list[dict[str, Any]]) -> str:
    for msg in messages:
        if msg.get("role") == "system":
            content = msg.get("content", "")
            m = re.search(r"([^\s`\"']+transcript\.json)", content)
            if m:
                return m.group(1)
    return ""


class ScriptedFreehandServer:
    """Loopback OpenAI Chat Completions server scripting a realistic FreeHand run."""

    def __init__(self, python_exe: str) -> None:
        self.python_exe = python_exe
        self.turn = 0
        self.observations: dict[str, Any] = {
            "tool_names_seen": [],
            "system_prompt_words": 0,
            "saw_spill_marker": False,
            "saw_rejection_notice": False,
            "saw_adopted_summary": False,
            "transcript_path": "",
        }
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                return

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                resp = outer.handle_completion(body)
                if body.get("stream"):
                    chunks = outer.to_sse_chunks(resp)
                    payload = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
                    encoded = payload.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Content-Length", str(len(encoded)))
                    self.end_headers()
                    self.wfile.write(encoded)
                    return
                encoded = json.dumps(resp).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)

        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self._httpd.server_address[1]
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}/v1"

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()

    def handle_completion(self, req: dict[str, Any]) -> dict[str, Any]:
        self.turn += 1
        messages = req.get("messages", [])
        tools = req.get("tools", [])

        if self.turn == 1:
            self.observations["tool_names_seen"] = [
                t.get("function", {}).get("name", "") for t in tools
            ]
            sys_msgs = [m.get("content", "") for m in messages if m.get("role") == "system"]
            if sys_msgs:
                self.observations["system_prompt_words"] = len(sys_msgs[0].split())
            self.observations["transcript_path"] = _extract_transcript_path(messages)
            return self._tool_call(
                "call_1",
                "run_command",
                {
                    "command": self.python_exe,
                    "args": ["-m", "unittest", "discover", "-s", "tests", "-v"],
                },
            )

        all_text = "\n".join(str(m.get("content", "")) for m in messages)
        if "[full redacted output:" in all_text:
            self.observations["saw_spill_marker"] = True
        if "Transcript edit rejected:" in all_text:
            self.observations["saw_rejection_notice"] = True
        if "Summarized initial test run:" in all_text:
            self.observations["saw_adopted_summary"] = True

        tp = self.observations["transcript_path"]
        if self.turn == 2:
            # Deliberately test TOKN's structural validation by attempting an illegal rewrite.
            return self._tool_call(
                "call_2",
                "run_command",
                {"command": self.python_exe, "args": ["-c", _tamper_transcript_script(tp)]},
            )
        if self.turn == 3:
            # Apply the 3 real bug fixes and cleanly summarize Turn 1's noisy output.
            return self._tool_call(
                "call_3",
                "run_command",
                {
                    "command": self.python_exe,
                    "args": ["-c", _valid_summarize_and_fix_script(tp)],
                },
            )
        if self.turn == 4:
            # Re-run unit tests to confirm everything passes.
            return self._tool_call(
                "call_4",
                "run_command",
                {
                    "command": self.python_exe,
                    "args": ["-m", "unittest", "discover", "-s", "tests", "-v"],
                },
            )
        return {
            "id": f"chatcmpl-fh-{self.turn}",
            "object": "chat.completion",
            "choices": [
                {
                    "index": 0,
                    "finish_reason": "stop",
                    "message": {
                        "role": "assistant",
                        "content": (
                            "Fixed all 3 bugs and verified with `python -m unittest discover -s tests -v` (5/5 passing):\n"
                            "1. `ledger/pricing.py`: applied pre-tax `coupon_amount` before `tax_rate`.\n"
                            "2. `ledger/pricing.py`: preserved negative credit balance when `allow_credit=True`.\n"
                            "3. `ledger/reconcile.py`: preserved first-write-wins semantics on duplicate `tx_id` replays."
                        ),
                    },
                }
            ],
            "usage": {"prompt_tokens": 600, "completion_tokens": 90, "total_tokens": 690},
        }

    @staticmethod
    def to_sse_chunks(resp: dict[str, Any]) -> list[dict[str, Any]]:
        choice = resp["choices"][0]
        msg = choice["message"]
        finish = choice["finish_reason"]
        delta: dict[str, Any] = {"role": "assistant"}
        if msg.get("content"):
            delta["content"] = msg["content"]
        if msg.get("tool_calls"):
            delta["tool_calls"] = [
                {
                    "index": idx,
                    "id": tc["id"],
                    "type": "function",
                    "function": {
                        "name": tc["function"]["name"],
                        "arguments": tc["function"]["arguments"],
                    },
                }
                for idx, tc in enumerate(msg["tool_calls"])
            ]
        return [
            {
                "id": resp["id"],
                "object": "chat.completion.chunk",
                "choices": [{"index": 0, "delta": delta, "finish_reason": None}],
            },
            {
                "id": resp["id"],
                "object": "chat.completion.chunk",
                "choices": [{"index": 0, "delta": {}, "finish_reason": finish}],
                "usage": resp.get("usage"),
            },
        ]

    @staticmethod
    def _tool_call(call_id: str, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": f"chatcmpl-{call_id}",
            "object": "chat.completion",
            "choices": [
                {
                    "index": 0,
                    "finish_reason": "tool_calls",
                    "message": {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": call_id,
                                "type": "function",
                                "function": {
                                    "name": name,
                                    "arguments": json.dumps(arguments),
                                },
                            }
                        ],
                    },
                }
            ],
            "usage": {"prompt_tokens": 500, "completion_tokens": 60, "total_tokens": 560},
        }


def resolve_tokn(explicit: str | None) -> str:
    if explicit:
        return explicit
    found = shutil.which("tokn") or shutil.which("tokn.exe")
    if not found:
        raise SystemExit(
            "ERROR: `tokn` not found on PATH. Install TOKN v0.3.143+ or pass --tokn <path>."
        )
    return found


def prepare_workspace(keep_dir: pathlib.Path | None) -> pathlib.Path:
    if keep_dir is not None:
        ws = keep_dir.resolve()
        if ws.exists():
            shutil.rmtree(ws)
        shutil.copytree(FIXTURE_DIR, ws)
    else:
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="tokn-freehand-example-"))
        ws = tmp / "repo"
        shutil.copytree(FIXTURE_DIR, ws)
    subprocess.run(["git", "init", "-q"], cwd=str(ws), check=False)
    return ws


def run_verify_after_edit_guard(tokn_bin: str, ws: pathlib.Path, env: dict[str, str]) -> bool:
    proc = subprocess.run(
        [
            tokn_bin,
            "agent-run",
            "--mode",
            "freehand",
            "--verify-after-edit",
            "--repo-root",
            str(ws),
            "--prompt",
            "Inspect the workspace.",
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
    ok = proc.returncode != 0 and "--verify-after-edit" in combined and "--mode lean" in combined
    print(f"[guard] --mode freehand --verify-after-edit refused: {'PASS' if ok else 'FAIL'} (rc={proc.returncode})")
    if not ok:
        print(combined)
    return ok


def run_offline(tokn_bin: str, keep_dir: pathlib.Path | None) -> int:
    ws = prepare_workspace(keep_dir)
    server = ScriptedFreehandServer(sys.executable)
    server.start()
    try:
        env = os.environ.copy()
        env.update(
            {
                "TOKN_NO_REGISTER": "1",
                "TOKN_NO_UPDATE_CHECK": "1",
                "NOSPACE_MODEL_PROVIDER": "openai",
                "NOSPACE_MODEL_NAME": "gpt-5.4",
                "OPENAI_API_KEY": "sk-local-offline-demo-key",
                "OPENAI_BASE_URL": server.base_url,
            }
        )
        print(f"[offline] Workspace: {ws}")
        print(f"[offline] Loopback mock provider: {server.base_url}")

        # 1. Confirm host-verifier guard refusal first.
        guard_ok = run_verify_after_edit_guard(tokn_bin, ws, env)

        # 2. Run FreeHand end-to-end.
        proc = subprocess.run(
            [
                tokn_bin,
                "agent-run",
                "--mode",
                "freehand",
                "--repo-root",
                str(ws),
                "--max-steps",
                "8",
                "--usage-analytics=false",
                "--prompt",
                TASK_PROMPT,
            ],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        print(f"[offline] tokn exit code: {proc.returncode}")
        if proc.returncode != 0:
            print("STDOUT:\n", proc.stdout)
            print("STDERR:\n", proc.stderr)
            return 1

        obs = server.observations
        print("\n=== FreeHand Runtime Observations ===")
        print(f"Advertised tools:        {obs['tool_names_seen']}")
        print(f"System prompt words:     {obs['system_prompt_words']}")
        print(f"Saw >12 KiB spill link:  {obs['saw_spill_marker']}")
        print(f"Saw rejected-edit alert: {obs['saw_rejection_notice']}")
        print(f"Saw adopted summary:     {obs['saw_adopted_summary']}")

        failures: list[str] = []
        if not guard_ok:
            failures.append("--verify-after-edit guard did not refuse cleanly")
        if obs["tool_names_seen"] != ["run_command"]:
            failures.append(f"expected single tool ['run_command'], got {obs['tool_names_seen']}")
        if not obs["saw_spill_marker"]:
            failures.append("expected >12 KiB spill marker in Turn 2 tool result")
        if not obs["saw_rejection_notice"]:
            failures.append("expected 'Transcript edit rejected:' notice after tampered transcript")
        if not obs["saw_adopted_summary"]:
            failures.append("expected summarized Turn 1 content after valid transcript edit")

        print("\n=== Independent Workspace & Audit Verification ===")
        report = verify_workspace(
            ws,
            require_spill=True,
            require_adopted_edit=True,
            require_rejected_edit=True,
        )
        print(f"Tests passed:     {report['tests_passed']}")
        print(f"Spill logs:       {len(report['spill_logs'])} ({sum(s['bytes'] for s in report['spill_logs'])} bytes)")
        print(f"Audit events:     {[e['event'] for e in report['audit_events']]}")
        for e in report["audit_events"]:
            print(
                f"  step={e['step']} event={e['event']} "
                f"tokens={e['before_tokens']}->{e['after_tokens']} "
                f"before_sha={e['before_sha256'][:12]} after_sha={e['after_sha256'][:12]}"
            )
        failures.extend(report["errors"])

        if failures:
            print("\nOFFLINE SHOWCASE FAILED:")
            for f in failures:
                print(f"  * {f}")
            return 1

        print("\nOFFLINE SHOWCASE PASSED")
        return 0
    finally:
        server.stop()
        if keep_dir is None:
            shutil.rmtree(ws.parent, ignore_errors=True)


def run_live(
    tokn_bin: str,
    keep_dir: pathlib.Path | None,
    provider: str | None,
    model: str | None,
    air_gap: bool,
    max_steps: int,
) -> int:
    ws = prepare_workspace(keep_dir)
    env = os.environ.copy()
    env.setdefault("TOKN_NO_REGISTER", "1")
    env.setdefault("TOKN_NO_UPDATE_CHECK", "1")
    cmd = [
        tokn_bin,
        "agent-run",
        "--mode",
        "freehand",
        "--repo-root",
        str(ws),
        "--max-steps",
        str(max_steps),
        "--prompt",
        TASK_PROMPT,
    ]
    if provider:
        cmd.extend(["--model-provider", provider])
    if model:
        cmd.extend(["--model-name", model])
    if air_gap:
        cmd.append("--air-gap")

    print(f"[live] Workspace: {ws}")
    print(f"[live] Running: {' '.join(cmd[:-2])} --prompt <task>")
    proc = subprocess.run(cmd, env=env, check=False)
    report = verify_workspace(ws, require_spill=False, require_adopted_edit=False)
    print(f"\n[live] tokn rc={proc.returncode}, unittest passed={report['tests_passed']}")
    print(f"[live] spill logs={len(report['spill_logs'])}, audit events={len(report['audit_events'])}")
    if keep_dir is None:
        print(f"[live] Inspect artifacts at: {ws} (pass --work-dir to choose a fixed folder)")
    return 0 if (proc.returncode == 0 and report["tests_passed"]) else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="TOKN FreeHand mode showcase")
    parser.add_argument(
        "--profile",
        choices=["offline", "live", "guard"],
        default="offline",
        help="Execution profile (default: offline)",
    )
    parser.add_argument("--tokn", default=None, help="Path to tokn binary (default: auto-discover on PATH)")
    parser.add_argument("--work-dir", type=pathlib.Path, default=None, help="Keep scratch workspace at this path")
    parser.add_argument("--provider", default=None, help="Live mode provider override (e.g. openai, anthropic, bedrock, ollama)")
    parser.add_argument("--model", default=None, help="Live mode model override (e.g. global.amazon.ergo-1.0)")
    parser.add_argument("--air-gap", action="store_true", help="Pass --air-gap for local Ollama / vLLM runs")
    parser.add_argument("--max-steps", type=int, default=16, help="Max steps for live runs (default: 16)")
    args = parser.parse_args()

    tokn_bin = resolve_tokn(args.tokn)

    if args.profile == "guard":
        ws = prepare_workspace(args.work_dir)
        try:
            env = os.environ.copy()
            env.update({"TOKN_NO_REGISTER": "1", "TOKN_NO_UPDATE_CHECK": "1", "OPENAI_API_KEY": "sk-dummy"})
            return 0 if run_verify_after_edit_guard(tokn_bin, ws, env) else 1
        finally:
            if args.work_dir is None:
                shutil.rmtree(ws.parent, ignore_errors=True)

    if args.profile == "offline":
        return run_offline(tokn_bin, args.work_dir)

    return run_live(tokn_bin, args.work_dir, args.provider, args.model, args.air_gap, args.max_steps)


if __name__ == "__main__":
    sys.exit(main())
