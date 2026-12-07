"""Scan tracked files and optional introduced Git trees; never print matches."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
RULES = {
    "quantikmind-api-key": re.compile(rb"qm_(?:dev|live)_[A-Za-z0-9_-]{16,}"),
    "github-token": re.compile(rb"(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})"),
    "aws-access-key": re.compile(rb"(?:AKIA|ASIA)[A-Z0-9]{16}"),
    "private-key": re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    "credential-url": re.compile(rb"(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis)://[^\s:/]+:[^\s@]+@"),
}
ASSIGNMENT = re.compile(
    rb"(?im)^\s*(?:api[_-]?key|QMIND_API_KEY|access_token|client_secret)\s*[:=]\s*[\"']?([^\s\"'#]+)"
)
PLACEHOLDERS = {b"replace-me", b"<redacted>", b"null", b"none", b"''", b'""'}


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def scan(path: str, data: bytes, ref: str = "worktree") -> list[str]:
    for pattern in RULES.values():
        path = pattern.sub(b"[REDACTED]", path.encode("utf-8")).decode("utf-8")
    findings = []
    for rule, pattern in RULES.items():
        for match in pattern.finditer(data):
            line = data[:match.start()].count(b"\n") + 1
            findings.append(f"{ref}:{path}:{line}: {rule} [REDACTED]")
    for match in ASSIGNMENT.finditer(data):
        value = match.group(1).rstrip(b",}")
        if value.lower() in PLACEHOLDERS or value.startswith((b"${", b"<")):
            continue
        line = data[:match.start()].count(b"\n") + 1
        findings.append(f"{ref}:{path}:{line}: literal-credential [REDACTED]")
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--since", help="Also scan commit trees introduced after this base SHA")
    parser.add_argument("--history", action="store_true", help="Audit all reachable history (known historical findings fail)")
    args = parser.parse_args()
    findings = []
    for raw_path in git("ls-files", "-z").split(b"\0"):
        if not raw_path:
            continue
        path = raw_path.decode("utf-8")
        target = ROOT / path
        if target.is_file():
            findings.extend(scan(path, target.read_bytes()))
    commits = []
    if args.history:
        commits = git("rev-list", "--all").decode().splitlines()
    elif args.since and set(args.since) != {"0"}:
        if not re.fullmatch(r"[0-9a-fA-F]{40,64}", args.since):
            parser.error("--since must be a full Git commit SHA")
        base_exists = subprocess.run(
            ["git", "-C", str(ROOT), "cat-file", "-e", f"{args.since}^{{commit}}"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ).returncode == 0
        if base_exists:
            commits = git("rev-list", f"{args.since}..HEAD").decode().splitlines()
        else:
            print("Comparison base unavailable; auditing all reachable history.")
            commits = git("rev-list", "--all").decode().splitlines()
    seen = set()
    for commit in commits:
        for record in git("ls-tree", "-r", "-z", commit).split(b"\0"):
            if not record:
                continue
            metadata, path_bytes = record.split(b"\t", 1)
            _, kind, oid = metadata.split()
            if kind != b"blob" or oid in seen:
                continue
            seen.add(oid)
            findings.extend(scan(path_bytes.decode("utf-8"), git("cat-file", "blob", oid.decode()), commit[:12]))
    for finding in sorted(set(findings)):
        print(finding)
    print(f"Secret scan: {len(set(findings))} finding(s); values suppressed.")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
