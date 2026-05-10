#!/usr/bin/env python3
"""
secret_scanner.py — block commits that contain credentials.

Used by the claude-history skill before every commit. Reads files from the
staged diff (or stdin), reports any matches, exits non-zero if any are found.

Usage:
    # Scan the staged diff in the current git repo:
    python secret_scanner.py --staged

    # Scan a specific file:
    python secret_scanner.py path/to/file

    # Scan content from stdin:
    cat file | python secret_scanner.py -

Exit codes:
    0 — no secrets found
    1 — secrets found (commit should be refused)
    2 — invocation error
"""

import argparse
import math
import re
import subprocess
import sys
from pathlib import Path
from typing import Iterable, NamedTuple


class Finding(NamedTuple):
    path: str
    line_no: int
    rule: str
    excerpt: str


# Patterns that are very high signal — almost no false positives.
HIGH_SIGNAL_PATTERNS: list[tuple[str, str]] = [
    ("openai-style key", r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    ("anthropic api key", r"\bsk-ant-[A-Za-z0-9_-]{20,}\b"),
    ("google api key", r"\bAIza[0-9A-Za-z_-]{35}\b"),
    ("aws access key", r"\bAKIA[0-9A-Z]{16}\b"),
    ("aws secret access key (env)", r"AWS_SECRET_ACCESS_KEY\s*=\s*[A-Za-z0-9/+=]{40}"),
    ("github personal token", r"\bghp_[A-Za-z0-9]{36}\b"),
    ("github oauth token", r"\bgho_[A-Za-z0-9]{36}\b"),
    ("github app token", r"\b(ghu|ghs|ghr)_[A-Za-z0-9]{36}\b"),
    ("gitlab personal token", r"\bglpat-[A-Za-z0-9_-]{20,}\b"),
    ("slack token", r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    ("stripe live key", r"\bsk_live_[A-Za-z0-9]{20,}\b"),
    ("stripe restricted key", r"\brk_live_[A-Za-z0-9]{20,}\b"),
    ("twilio sid", r"\bAC[a-f0-9]{32}\b"),
    ("sendgrid key", r"\bSG\.[A-Za-z0-9_-]{22}\.[A-Za-z0-9_-]{43}\b"),
    ("npm token", r"\bnpm_[A-Za-z0-9]{36}\b"),
    ("pem private key", r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    ("openssh private key", r"-----BEGIN OPENSSH PRIVATE KEY-----"),
    (
        "connection string with password",
        r"\b(mongodb|mysql|postgres|postgresql|mssql|redis|amqp)(\+srv)?://[^:\s]+:[^@\s]+@",
    ),
    ("jwt", r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
]

# Lower-signal: high-entropy strings that appear next to secret-keywords.
SECRET_KEYWORD = re.compile(
    r"(?i)\b(secret|password|passwd|api[_-]?key|access[_-]?key|auth[_-]?token|bearer|private[_-]?key)\b"
)
QUOTED_VALUE = re.compile(r"""['"`]([A-Za-z0-9+/=_\-\.]{16,})['"`]""")

# Allow opt-out: line ending with `# claude-history: allow`
ALLOW_MARKER = re.compile(r"#\s*claude-history:\s*allow\b")


def shannon_entropy(s: str) -> float:
    if not s:
        return 0.0
    counts: dict[str, int] = {}
    for ch in s:
        counts[ch] = counts.get(ch, 0) + 1
    n = len(s)
    return -sum((c / n) * math.log2(c / n) for c in counts.values())


def redact(value: str) -> str:
    """Mask a found secret so the report doesn't leak it again."""
    if len(value) <= 8:
        return "*" * len(value)
    return value[:4] + "…" + "*" * 6 + "…" + value[-3:]


def scan_lines(lines: Iterable[str], path: str) -> list[Finding]:
    findings: list[Finding] = []
    for i, line in enumerate(lines, start=1):
        if ALLOW_MARKER.search(line):
            continue

        for rule, pattern in HIGH_SIGNAL_PATTERNS:
            for m in re.finditer(pattern, line):
                findings.append(
                    Finding(path, i, rule, redact(m.group(0)))
                )

        # entropy-based: only on lines with a secret keyword
        if SECRET_KEYWORD.search(line):
            for m in QUOTED_VALUE.finditer(line):
                value = m.group(1)
                if value.lower() in ("placeholder", "example", "your-secret-here", "redacted"):
                    continue
                if shannon_entropy(value) > 4.5 and len(value) >= 20:
                    findings.append(
                        Finding(path, i, "high-entropy near secret keyword", redact(value))
                    )
    return findings


def staged_diff_paths() -> list[str]:
    out = subprocess.run(
        ["git", "diff", "--staged", "--name-only", "--diff-filter=ACMR"],
        capture_output=True,
        text=True,
        check=True,
    )
    return [p for p in out.stdout.splitlines() if p.strip()]


def staged_blob(path: str) -> str:
    out = subprocess.run(
        ["git", "show", f":{path}"],
        capture_output=True,
        text=True,
    )
    return out.stdout if out.returncode == 0 else ""


def main() -> int:
    parser = argparse.ArgumentParser(description="Scan for committed secrets.")
    parser.add_argument(
        "--staged", action="store_true", help="Scan the git-staged diff in the current repo."
    )
    parser.add_argument(
        "paths", nargs="*", help="Files to scan (use '-' for stdin)."
    )
    args = parser.parse_args()

    findings: list[Finding] = []

    if args.staged:
        try:
            paths = staged_diff_paths()
        except subprocess.CalledProcessError:
            print("error: not a git repo or git not available", file=sys.stderr)
            return 2
        for p in paths:
            content = staged_blob(p)
            findings.extend(scan_lines(content.splitlines(), p))

    elif args.paths:
        for p in args.paths:
            if p == "-":
                content = sys.stdin.read()
                findings.extend(scan_lines(content.splitlines(), "<stdin>"))
            else:
                try:
                    text = Path(p).read_text(errors="replace")
                except OSError as e:
                    print(f"error reading {p}: {e}", file=sys.stderr)
                    return 2
                findings.extend(scan_lines(text.splitlines(), p))
    else:
        parser.print_help(sys.stderr)
        return 2

    if not findings:
        print("secret-scanner: no findings ✓")
        return 0

    print(f"secret-scanner: {len(findings)} finding(s) — commit refused ✗", file=sys.stderr)
    print("", file=sys.stderr)
    for f in findings:
        print(f"  {f.path}:{f.line_no}  [{f.rule}]  {f.excerpt}", file=sys.stderr)
    print("", file=sys.stderr)
    print("Options:", file=sys.stderr)
    print("  - move the secret to a non-tracked file and add the path to .gitignore", file=sys.stderr)
    print("  - replace it with a placeholder", file=sys.stderr)
    print("  - mark a verified false positive with `# claude-history: allow` at end of line", file=sys.stderr)
    print("  - if already pushed, run `git filter-repo` to remove from history", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
