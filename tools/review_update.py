"""Read-only review of the staged patch in this checkout. Never publishes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
import zlib

ROOT = Path(__file__).resolve().parents[1]
ALLOWED = re.compile(
    r"(?:SKILL|README(?:\.en)?)\.md|agents/openai\.yaml|docs/guide\.(?:en|zh-CN)\.md|"
    r"references/[\w-]+\.md|scripts/[\w-]+\.(?:py|jsxinc)|tools/[\w-]+\.py"
)
PNG = "docs/assets/pen-bridge.png"
PNGS = {PNG, "docs/assets/pen-before.png", "docs/assets/pen-after.png", "docs/assets/cover.png"}
# Only this reviewed illustration may retain its original C2PA content credentials.
ILLUSTRATION_SHA256 = "9f350911b3cc1d11407063778d9ea215d92957cea0d86ced712fd82663312601"
PEN = "examples/pen-demo.pen"
ART = {"docs/assets/cover.svg", "docs/assets/pen-bridge.svg", "tools/wordmark.svg"}
ASSETS = PNGS | ART | {PEN} | {f"docs/diagrams/{figure}-{lang}.{ext}"
                         for figure in ("pen-bridge", "studio", "workflow", "validation")
                         for lang in ("zh-cn", "en") for ext in ("html", "svg")}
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
          "Heuristic scan of added lines and selected asset blobs. Inspect visible content and "
          "the full diff for private details, then obtain fresh approval."]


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


def clean_png(data, name):
    """Static RGB(A) only. AE may write 16-bit samples to its rendered frame."""
    illustration = name == PNG
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return False
    pos = 8
    compressed = bytearray()
    fixed = {b"sRGB": 1, b"gAMA": 4, b"pHYs": 9, b"cHRM": 32}
    while pos + 12 <= len(data):
        length, chunk = struct.unpack_from(">I4s", data, pos)
        end = pos + 8 + length
        if end + 4 > len(data) or zlib.crc32(data[pos+4:end]) != struct.unpack_from(">I", data, end)[0]:
            return False
        body = data[pos+8:end]
        if pos == 8:
            if chunk != b"IHDR" or length != 13:
                return False
            w, h, depth, color, method, filtering, interlace = struct.unpack(">IIBBBBB", body)
            if not (1 <= w <= 4096 and 1 <= h <= 4096 and color in (2, 6)
                    and (depth == 8 or (depth == 16 and name == "docs/assets/pen-after.png"))
                    and method == filtering == interlace == 0):
                return False
            stride = w * (3 if color == 2 else 4) * (depth // 8) + 1
        elif chunk == b"IDAT":
            compressed.extend(body)
        elif illustration and chunk == b"caBX":
            if hashlib.sha256(data).hexdigest() != ILLUSTRATION_SHA256:
                return False
        elif chunk == b"IEND":
            if length or end + 4 != len(data):
                return False
            stream = zlib.decompressobj()
            pixels = stream.decompress(compressed, stride * h + 1)
            return (stream.eof and not stream.unused_data and len(pixels) == stride * h
                    and all(b <= 4 for b in pixels[::stride]))
        elif not illustration or compressed or fixed.pop(chunk, None) != length:
            return False
        pos = end + 4
    return False


def diagram_text(name, text):
    """Accept only the generator's static subset, with local SVG paint references."""
    html = name.endswith(".html")
    if html:
        text = re.sub(r"^\s*<!doctype html>", "", text, flags=re.I)
        text = re.sub(r"<meta ([^<>]*?)(?<!/)>", r"<meta \1/>", text)
    if re.search(r"<[!?]|xmlns:", text):
        raise ValueError()
    tree = ET.fromstring(text)
    ns = "{http://www.w3.org/2000/svg}"
    tags = {ns + tag for tag in "svg title desc defs pattern path marker g circle rect text".split()}
    if name in ART:
        tags.update(ns + tag for tag in ("linearGradient", "stop"))
    if html:
        tags.update("html head meta title style body main h1 figure".split())
    if tree.tag != ("html" if html else ns + "svg") or next(tree.iter(ns + "svg"), None) is None:
        raise ValueError()
    values = list(tree.itertext())
    for node in tree.iter():
        if node.tag not in tags:
            raise ValueError()
        for key, value in node.items():
            if not re.fullmatch(r"[\w-]+", key) or re.match(
                    r"on|href$|src$|http-equiv$|background$|action$|srcdoc$", key, re.I):
                raise ValueError()
            values.append(value)
    decoded = "\n".join(values)
    stripped = re.sub(r"url\(#[\w-]+\)", "", decoded)
    if re.search(r"\\|/\*|@|(?:url|expression|image-set|src)\s*\(", stripped, re.I):
        raise ValueError()
    return decoded


def unique_keys(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError()
    return fields


def clean_asset(name, oid):
    # Read the object ID in the fingerprinted raw diff, never a mutable path or index entry.
    if not re.fullmatch(rb"[a-f0-9]{40}(?:[a-f0-9]{24})?", oid):
        return False
    oid = oid.decode("ascii")
    size = int(git("cat-file", "-s", oid))
    if not 0 < size <= (16 if name in PNGS else 1) * 1024**2:
        return False
    data = git("cat-file", "blob", oid)
    if len(data) != size:
        return False
    try:
        if name in PNGS:
            return clean_png(data, name)
        raw = data.decode("utf-8")
        if name == PEN:
            obj = json.loads(raw, object_pairs_hook=unique_keys)
            if not isinstance(obj, dict) or not isinstance(obj.get("children"), list):
                return False
            decoded = json.dumps(obj, ensure_ascii=False, allow_nan=False)
            if re.search(r'"(?:url|href|src|script)"\s*:|"type"\s*:\s*"image"', decoded, re.I):
                return False
        else:
            decoded = diagram_text(name, raw)
        return not (re.search(r"//|(?:file|data|javascript):", decoded, re.I)
                    or any(pattern.search(raw) or pattern.search(decoded) for pattern in RISKS.values()))
    except (ValueError, ET.ParseError, zlib.error, RecursionError):
        return False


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
            old, new, _, oid, change = meta[1:].split()
            if name not in ASSETS and not ALLOWED.fullmatch(name):
                issues.append(f"{name}: path outside text allowlist")
            if change not in (b"A", b"M", b"D") or {old, new} - {b"000000", b"100644", b"100755"}:
                issues.append(f"{name}: unsupported mode or change")
            if name in ASSETS:
                if new != b"100644" or change not in (b"A", b"M") or not clean_asset(name, oid):
                    issues.append(f"{name}: unsafe or unsupported staged asset")
                if name in PNGS:
                    continue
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
