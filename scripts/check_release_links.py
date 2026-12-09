"""Reject expiring TOKN release links in published guides and example scripts."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUFFIXES = {".md", ".txt", ".json", ".html", ".py", ".sh", ".ps1", ".yml", ".yaml"}
PINNED_URL = re.compile(
    r"(?:https?://github\.com/bhakthan/tokn-dist/releases/(?:tag|download)/"
    r"|(?:https?://api\.github\.com/)?repos/bhakthan/tokn\-dist/releases/tags/)",
    re.IGNORECASE,
)
PINNED_COMMAND = re.compile(
    r"\bgh\s+release\s+(?:download|view)\b[^;\n]*\bv?\d+\.\d+", re.IGNORECASE
)


def violations(text: str) -> list[int]:
    return [
        number
        for number, line in enumerate(text.splitlines(), 1)
        if PINNED_URL.search(line)
        or (PINNED_COMMAND.search(line) and "bhakthan/tokn-dist" in line)
    ]


def check(root: Path = ROOT) -> list[str]:
    paths = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=root,
    ).decode("utf-8").split("\0")
    failures = []
    for name in sorted(set(paths)):
        if not name or Path(name).suffix not in SUFFIXES:
            continue
        # This is immutable traffic history, not installation guidance.
        if name == "docs/data/history.json" or name == "scripts/test_release_links.py":
            continue
        for line in violations((root / name).read_text(encoding="utf-8-sig")):
            failures.append(f"{name}:{line}: use the latest TOKN release, not an expiring tag")
    return failures


if __name__ == "__main__":
    errors = check()
    if errors:
        raise SystemExit("\n".join(errors))
    print("TOKN release links: no expiring version pins in guides or examples.")
