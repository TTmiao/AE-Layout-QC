"""Read-only review of the staged patch in this checkout. Never publishes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ALLOWED = re.compile(
    r"(?:SKILL|README(?:\.en)?)\.md|agents/openai\.yaml|docs/guide\.(?:en|zh-CN)\.md|"
    r"references/[\w-]+\.md|scripts/[\w-]+\.(?:py|jsxinc)|tools/[\w-]+\.py"
)
RISKS = {
    "private-path": re.compile(r"(?i)(?:\b[a-z]:[\\/]|\\\\[\w.-]+\\|/(?:Users|home|Volumes|mnt|private/var)/|[~]/|%USERPROFILE[%])"),
    "email": re.compile(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}"),
    "credential": re.compile(
        r"(?i)(?:\b(?:gh[pousr]_|github_pat_|sk-|xox[baprs]-)[\w-]{12,}|AKIA[A-Z0-9]{16}|"
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----|https?://[^/\s:@]+:[^/\s@]+@|"
        r"\bbearer\s+\S{8,}|\b(?:password|passwd|token|api[_-]?key|secret)\b['\" ]*[:=]\s*['\"]?[\w./+=-]{6,})"
    ),
}
LIMITS = ["Staged patch only. Unstaged and untracked files are excluded.",
          "Heuristic scan of added lines only. Review the full diff for private details and obtain fresh approval."]


def git(*args):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")
    return subprocess.run(["git", "--no-pager", "--no-replace-objects", *args],
                          cwd=ROOT, env=env, capture_output=True, check=True).stdout


def staged(base):
    if not re.fullmatch(r"[\w][\w./-]*", base):
        raise ValueError("Invalid local base reference")
    if Path(git("rev-parse", "--show-toplevel").decode().strip()).resolve() != ROOT:
        raise ValueError("Unexpected repository root")
    commit = git("rev-parse", "--verify", "--end-of-options", base + "^{commit}").strip()
    if commit != git("rev-parse", "--verify", "HEAD").strip():
        raise ValueError("HEAD differs from base. Review outstanding commits separately.")
    # A single invocation pairs status and mode records with the exact patch being hashed.
    patch = git("diff", "--cached", "--no-ext-diff", "--no-textconv", "--binary", "--full-index",
                "--no-renames", "--no-color", "--no-relative", "--abbrev=64",
                "--raw", "-z", "--patch", commit.decode(), "--")
    return commit, patch


def review(base, commit, patch, expect=None):
    paths, issues = [], []
    digest = hashlib.sha256(commit + b"\0" + patch).hexdigest()
    if expect is not None and expect.lower() != digest:
        issues.append("Fingerprint changed. Request a new review.")
    raw, separator, body = patch.partition(b"\0\0")
    if not patch:
        issues.append("No staged changes")
    elif not separator:
        raise ValueError("Unexpected Git output")
    else:
        fields = raw.split(b"\0")
        chunks = re.split(rb"(?m)^diff --git ", body)[1:]
        if len(fields) != 2 * len(chunks) or not chunks:
            raise ValueError("Cannot match file records to patches")
        for meta, path, part in zip(fields[::2], fields[1::2], chunks):
            name = path.decode("utf-8")
            paths.append(name)
            old, new, _, _, change = meta[1:].split()
            if not ALLOWED.fullmatch(name):
                issues.append(f"{name}: path outside text allowlist")
            if change not in (b"A", b"M", b"D") or {old, new} - {b"000000", b"100644", b"100755"}:
                issues.append(f"{name}: unsupported mode or change")
            if b"\nGIT binary patch\n" in part or b"\nBinary files " in part or b"\0" in part:
                issues.append(f"{name}: binary patch")
                continue
            text = part.decode("utf-8")
            findings = set()
            in_hunk = False
            for line in text.split("\n"):
                if line.startswith("@@ "):
                    in_hunk = True
                if in_hunk and line.startswith("+"):
                    findings.update(label for label, regex in RISKS.items() if regex.search(line[1:]))
            issues.extend(f"{name}: possible {risk}" for risk in sorted(findings))
    return dict(status="blocked" if issues else "review", base=base, baseCommit=commit.decode(),
                paths=paths, sha256=digest, issues=issues, limits=LIMITS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="origin/main")
    parser.add_argument("--expect", help="Require a previous SHA-256 fingerprint")
    args = parser.parse_args()
    try:
        if args.expect is not None and not re.fullmatch("[0-9a-fA-F]{64}", args.expect):
            raise ValueError("Expected 64 hexadecimal characters")
        result = review(args.base, *staged(args.base), args.expect)
    except (OSError, subprocess.CalledProcessError, UnicodeError):
        result = dict(status="invalid", issues=["Git unavailable, unresolved local ref or non-UTF-8 patch"])
    except ValueError as exc:
        result = dict(status="invalid", issues=[str(exc)])
    print(json.dumps(result, indent=2))
    return {"review": 0, "blocked": 1, "invalid": 2}[result["status"]]


if __name__ == "__main__":
    sys.exit(main())
