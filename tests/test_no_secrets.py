"""Guard against committing common secret formats.

Runs in CI with the normal test suite (no extra scanner dependency). It only
knows high-confidence token shapes, so it catches the classic leaks (a pasted
API key, a private key block) without flagging ordinary words.
"""

import re
import subprocess
from pathlib import Path

PATTERNS = {
    "github token": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})\b"),
    "pypi token": re.compile(r"\bpypi-[A-Za-z0-9_-]{50,}\b"),
    "google api key": re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    "aws access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "slack token": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b"),
    "private key block": re.compile(r"-----BEGIN (?:(?:RSA|EC|OPENSSH|DSA|PGP) )?PRIVATE KEY-----"),
}


def _tracked_files(root: Path) -> list[str]:
    out = subprocess.check_output(["git", "ls-files"], cwd=root, text=True)
    return out.splitlines()


def test_no_secret_patterns_in_tracked_files():
    root = Path(__file__).resolve().parent.parent
    hits = []
    for name in _tracked_files(root):
        path = root / name
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for label, pattern in PATTERNS.items():
            if pattern.search(text):
                hits.append(f"{name}: {label}")
    assert not hits, f"possible secrets in tracked files: {hits}"


def test_scan_patterns_actually_match_fixtures():
    """The guard above is worthless if its patterns never match anything."""
    fake_github = "ghp_" + "A" * 36
    fake_aws = "AKIA" + "B" * 16
    fake_google = "AIza" + "C" * 35
    assert PATTERNS["github token"].search(fake_github)
    assert PATTERNS["aws access key"].search(fake_aws)
    assert PATTERNS["google api key"].search(fake_google)
    assert PATTERNS["private key block"].search("-----BEGIN OPENSSH PRIVATE KEY-----")
