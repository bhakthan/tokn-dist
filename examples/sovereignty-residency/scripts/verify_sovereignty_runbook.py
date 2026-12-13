#!/usr/bin/env python3
"""Verify the sovereignty residency runbook against a TOKN binary.

Each check runs in its own temporary directory. TOKN_HOME, HOME, and
USERPROFILE point into that directory, inherited TOKN_SOVEREIGNTY* variables
are removed, and the working directory is a scratch repository. Nothing is
written into the example directory.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Dict, Iterator, Optional, Sequence, Tuple


EXAMPLE_ROOT = Path(__file__).resolve().parent.parent
POLICY_DIR = EXAMPLE_ROOT / "policies"
MINIMUM_VERSION: Tuple[int, ...] = (0, 3, 158)
REGION_CODES = ["AU", "CA", "CH", "DE", "EU", "FR", "IN", "JP", "LOCAL", "SG", "UK", "US"]
SOVEREIGNTY_ENV = (
    "TOKN_SOVEREIGNTY",
    "TOKN_SOVEREIGNTY_ALLOW_HOSTS",
    "TOKN_SOVEREIGNTY_LOCKED",
    "TOKN_SOVEREIGNTY_REGION",
)
VIOLATION = "sovereignty violation"

FRANKFURT = "https://bedrock-runtime.eu-central-1.amazonaws.com/v1"
ZURICH = "https://bedrock-runtime.eu-central-2.amazonaws.com/v1"
PARIS = "https://bedrock-runtime.eu-west-3.amazonaws.com/v1"
US_EAST = "https://bedrock-runtime.us-east-1.amazonaws.com/v1"
SPOOF = "https://eu-central-1.us-east-1.amazonaws.com/v1"
AZURE = "https://clinic-de-ai.openai.azure.com/openai/deployments/gpt/chat/completions"
GATEWAY = "https://gateway.rhein-alpen.example.eu/v1"
MISTRAL = "https://api.mistral.ai/v1"
OPENAI = "https://api.openai.com/v1"
OLLAMA = "http://127.0.0.1:11434/api/chat"
LOCALHOST = "http://localhost:8080/v1"

ILLEGAL_PROJECT_CASES = [
    ("project-illegal-widen-us.json", "cannot be relaxed or switched to US"),
    ("project-illegal-disable-off.json", "cannot be disabled at runtime"),
    ("project-illegal-unlock.json", "cannot be unlocked"),
    ("project-illegal-telemetry-on.json", "cannot re-enable external telemetry"),
    ("project-unknown-field.json", 'json: unknown field "bypass"'),
]

ROUTE_CASES = [
    ("DE", "precmed", "summarize de-identified variant evidence"),
    ("CH", "finrisk", "summarize a reviewed liquidity stress scenario"),
    ("FR", "batterypass", "check a passport dataset for chemistry disclosure consistency"),
    ("LOCAL", "nucsci", "review a synthetic criticality summary"),
]


class VerificationError(RuntimeError):
    """A documented receipt did not match what the binary printed."""


def build_environment(home: Path) -> Dict[str, str]:
    env = {key: value for key, value in os.environ.items() if key not in SOVEREIGNTY_ENV}
    env.update(
        {
            "TOKN_HOME": str(home),
            "HOME": str(home),
            "USERPROFILE": str(home),
            "LOCALAPPDATA": str(home / "localappdata"),
            "XDG_CONFIG_HOME": str(home / "config"),
            "XDG_CACHE_HOME": str(home / "cache"),
            "TOKN_NO_REGISTER": "1",
            "TOKN_NO_UPDATE_CHECK": "1",
        }
    )
    return env


class Sandbox:
    """One scratch operator home (user layer) and project repository (repo layer)."""

    def __init__(self, tokn: str, root: Path) -> None:
        self.tokn = tokn
        self.home = root / "home"
        self.repo = root / "repo"
        self.home.mkdir()
        (self.repo / ".nospace").mkdir(parents=True)
        self.env = build_environment(self.home)

    def install_user(self, fixture: str) -> None:
        shutil.copyfile(POLICY_DIR / fixture, self.home / "sovereignty.json")

    def install_project(self, fixture: str) -> None:
        shutil.copyfile(POLICY_DIR / fixture, self.repo / ".nospace" / "sovereignty.json")

    def run(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [self.tokn, *args],
            cwd=str(self.repo),
            env=self.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            errors="replace",
            check=False,
        )


@contextlib.contextmanager
def sandbox(tokn: str) -> Iterator[Sandbox]:
    with tempfile.TemporaryDirectory(prefix="sovereignty-runbook-") as root:
        yield Sandbox(tokn, Path(root))


def require_exit(label: str, result: subprocess.CompletedProcess, ok: bool, needle: str) -> None:
    output = result.stdout + result.stderr
    if ok:
        matched = result.returncode == 0 and needle in result.stdout
        expectation = f"exit 0 with {needle!r} on stdout"
    else:
        matched = result.returncode != 0 and needle in output
        expectation = f"non-zero exit with {needle!r}"
    if not matched:
        raise VerificationError(f"{label}: expected {expectation}\n--- output ---\n{output}")
    print(f"PASS  {label}")


def run_json(sb: Sandbox, *args: str) -> Any:
    result = sb.run(*args)
    if result.returncode != 0:
        raise VerificationError(
            f"tokn {' '.join(args)} exited {result.returncode}\n{result.stdout}{result.stderr}"
        )
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise VerificationError(f"tokn {' '.join(args)} did not print JSON: {exc}") from exc


def check_args(url: str, region: Optional[str]) -> Sequence[str]:
    args = ["sovereignty", "check", url]
    if region is not None:
        args += ["--region", region]
    return args


def expect_allowed(sb: Sandbox, label: str, url: str, code: str, region: Optional[str] = None) -> None:
    result = sb.run(*check_args(url, region))
    require_exit(label, result, ok=True, needle=f"ALLOWED [{code}]: {url}")


def expect_refused(
    sb: Sandbox,
    label: str,
    url: str,
    region: Optional[str] = None,
    needle: str = VIOLATION,
) -> None:
    result = sb.run(*check_args(url, region))
    require_exit(label, result, ok=False, needle=needle)


def parse_version(stdout: str) -> Tuple[int, ...]:
    first = stdout.splitlines()[0] if stdout.strip() else ""
    match = re.search(r"(\d+)\.(\d+)\.(\d+)", first)
    if match is None:
        raise VerificationError(f"cannot read a semantic version from {first!r}")
    return tuple(int(part) for part in match.groups())


def verify_binary(tokn: str) -> None:
    with sandbox(tokn) as sb:
        version = sb.run("version")
        if version.returncode != 0:
            raise VerificationError(f"tokn version failed:\n{version.stderr}")
        found = parse_version(version.stdout)
        if found < MINIMUM_VERSION:
            raise VerificationError(
                f"TOKN {'.'.join(map(str, found))} is older than v0.3.158; install v0.3.158 or newer"
            )
        print(f"PASS  tokn {'.'.join(map(str, found))} meets the v0.3.158 minimum")

        codes = [entry["code"] for entry in run_json(sb, "sovereignty", "regions", "--json")]
        if codes != REGION_CODES:
            raise VerificationError(f"sovereignty regions returned {codes!r}; expected {REGION_CODES!r}")
        print("PASS  sovereignty regions --json lists the 12 documented codes in code order")

        for code in REGION_CODES:
            status = run_json(sb, "sovereignty", "status", "--region", code, "--json")
            if status["policy"]["region"] != code or status["profile"]["code"] != code:
                raise VerificationError(f"--region {code} did not activate {code}: {status['policy']}")
        print("PASS  each of the 12 codes activates through --region with its own profile")

        flag = run_json(sb, "--sovereignty", "EU", "sovereignty", "status", "--json")
        if flag["policy"]["region"] != "EU":
            raise VerificationError(f"--sovereignty EU reported {flag['policy']['region']!r}")
        print("PASS  --sovereignty EU sovereignty status --json reports EU")


def verify_jurisdictions(tokn: str) -> None:
    with sandbox(tokn) as sb:
        expect_allowed(sb, "DE allows Frankfurt AWS eu-central-1", FRANKFURT, "DE", region="DE")
        expect_refused(sb, "DE refuses US East AWS us-east-1", US_EAST, region="DE")
        expect_refused(sb, "DE refuses spoofed host eu-central-1.us-east-1.amazonaws.com", SPOOF, region="DE")
        expect_refused(
            sb,
            "DE refuses unbound regionless Azure OpenAI host",
            AZURE,
            region="DE",
            needle="does not prove regional processing residency",
        )
        expect_allowed(sb, "CH allows Zurich AWS eu-central-2", ZURICH, "CH", region="CH")
        expect_refused(sb, "EU refuses Zurich eu-central-2 (outside EU/EEA profile)", ZURICH, region="EU")
        expect_allowed(sb, "EU allows Frankfurt AWS eu-central-1", FRANKFURT, "EU", region="EU")
        expect_allowed(sb, "FR allows named sovereign host api.mistral.ai", MISTRAL, "FR", region="FR")
        expect_allowed(sb, "FR allows Paris AWS eu-west-3", PARIS, "FR", region="FR")
        expect_refused(sb, "FR refuses api.openai.com", OPENAI, region="FR")
        expect_allowed(sb, "LOCAL allows loopback 127.0.0.1 inference", OLLAMA, "LOCAL", region="LOCAL")
        expect_allowed(sb, "LOCAL allows localhost inference", LOCALHOST, "LOCAL", region="LOCAL")
        expect_refused(sb, "LOCAL refuses EU AWS eu-central-1", FRANKFURT, region="LOCAL")
        expect_refused(sb, "LOCAL refuses named host api.mistral.ai", MISTRAL, region="LOCAL")


def verify_azure_binding(tokn: str) -> None:
    with sandbox(tokn) as sb:
        sb.install_user("de-declared-region-only.json")
        expect_refused(
            sb,
            "declared_cloud_region alone does not satisfy the regionless Azure host",
            AZURE,
            needle="does not prove regional processing residency",
        )
    with sandbox(tokn) as sb:
        sb.install_user("de-precmed-verified-azure.json")
        expect_allowed(sb, "verified_resource_regions binds the exact Azure host to germanywestcentral", AZURE, "DE")
        expect_refused(sb, "the exact-host binding does not extend to US East", US_EAST)


def verify_layering(tokn: str) -> None:
    for fixture, needle in ILLEGAL_PROJECT_CASES:
        with sandbox(tokn) as sb:
            sb.install_user("user-eu-locked.json")
            sb.install_project(fixture)
            result = sb.run("sovereignty", "status", "--json")
            require_exit(f"{fixture} fails closed under the locked EU operator layer", result, ok=False, needle=needle)

    with sandbox(tokn) as sb:
        sb.install_user("user-eu-locked.json")
        expect_allowed(sb, "locked EU operator layer allows its own gateway host", GATEWAY, "EU")
        flag = sb.run("--sovereignty", "US", "sovereignty", "status", "--json")
        require_exit("--sovereignty US cannot widen the locked EU layer", flag, ok=False, needle="cannot be relaxed or switched to US")

        sb.install_project("project-de-narrow.json")
        policy = run_json(sb, "sovereignty", "status", "--json")["policy"]
        if (
            policy.get("region") != "DE"
            or policy.get("locked") is not True
            or policy.get("source") != "project-config"
            or "allowed_hosts" in policy
            or policy.get("suppress_external_telemetry") is not True
        ):
            raise VerificationError(f"DE narrowing produced an unexpected policy: {policy}")
        print("PASS  repository narrowing to DE keeps the lock and telemetry suppression, and drops the EU host exception")
        expect_refused(sb, "the EU-only gateway is refused after narrowing to DE", GATEWAY)


def verify_airgap(tokn: str) -> None:
    with sandbox(tokn) as sb:
        sb.install_user("user-eu-locked.json")
        sb.install_project("local-nucsci-airgap.json")
        policy = run_json(sb, "sovereignty", "status", "--json")["policy"]
        if (
            policy.get("region") != "LOCAL"
            or policy.get("locked") is not True
            or policy.get("suppress_external_telemetry") is not True
        ):
            raise VerificationError(f"LOCAL narrowing produced an unexpected policy: {policy}")
        print("PASS  LOCAL narrows the locked EU layer and keeps the lock and telemetry suppression")
        expect_allowed(sb, "LOCAL air gap allows 127.0.0.1 inference", OLLAMA, "LOCAL")
        expect_allowed(sb, "LOCAL air gap allows localhost inference", LOCALHOST, "LOCAL")
        expect_refused(sb, "LOCAL air gap refuses EU AWS eu-central-1", FRANKFURT)
        expect_refused(sb, "LOCAL air gap refuses the EU-only gateway", GATEWAY)


def route_plan(sb: Sandbox, region: Optional[str], domain: str, prompt: str) -> Any:
    args = ["route", "harness", "--domain", domain, "--prompt", prompt, "--json"]
    if region is not None:
        args = ["--sovereignty", region, *args]
    return run_json(sb, *args)


def verify_route_composition(tokn: str) -> None:
    with sandbox(tokn) as sb:
        baseline = route_plan(sb, None, "precmed", ROUTE_CASES[0][2])
        if baseline.get("sovereignty_region"):
            raise VerificationError(f"route harness without a flag reported {baseline.get('sovereignty_region')!r}")
        print("PASS  route harness without --sovereignty reports no sovereignty region")

        for region, domain, prompt in ROUTE_CASES:
            plan = route_plan(sb, region, domain, prompt)
            if plan.get("sovereignty_region") != region or not plan.get("policy_digest"):
                raise VerificationError(f"--sovereignty {region} route harness --domain {domain} returned {plan}")
            print(f"PASS  --sovereignty {region} route harness --domain {domain} reports sovereignty_region {region}")

        de = route_plan(sb, "DE", "precmed", ROUTE_CASES[0][2])
        eu = route_plan(sb, "EU", "precmed", ROUTE_CASES[0][2])
        if de["policy_digest"] == eu["policy_digest"]:
            raise VerificationError("DE and EU produced the same policy_digest for the same plan")
        print("PASS  DE and EU produce different policy_digest values for the same plan")


def run_all(tokn: str) -> None:
    verify_binary(tokn)
    verify_jurisdictions(tokn)
    verify_azure_binding(tokn)
    verify_layering(tokn)
    verify_airgap(tokn)
    verify_route_composition(tokn)


def resolve_tokn(value: str) -> str:
    found = shutil.which(value)
    if found is None:
        raise VerificationError(
            f"TOKN executable {value!r} was not found.\n"
            "  What is missing: the TOKN CLI, v0.3.158 or newer.\n"
            "  Why it is needed: every check runs `tokn sovereignty` or `tokn route`.\n"
            "  Fix: put tokn on PATH, or pass --tokn <path-to-binary>.\n"
            "  Verify: tokn version"
        )
    return found


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Verify the sovereignty residency runbook against a TOKN binary.")
    parser.add_argument("--tokn", default="tokn", help="path to the TOKN executable (default: tokn)")
    return parser.parse_args()


def main() -> int:
    if sys.version_info < (3, 9):
        print("FAIL  Python 3.9 or newer is required", file=sys.stderr)
        return 2
    args = parse_args()
    try:
        run_all(resolve_tokn(args.tokn))
    except (VerificationError, OSError) as exc:
        print(f"FAIL  {exc}", file=sys.stderr)
        return 1
    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
