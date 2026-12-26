"""Capture a saved local Pen desktop frame as layout JSON and a 1x PNG.

Windows, Python 3.9+, Pillow, Pen desktop 2.0.5. Use plain saved frames, local
assets and stable node IDs. Save changes before capture. No Pen edits.
"""
import argparse
import hashlib
from io import BytesIO
import json
import math
import os
from pathlib import Path, PureWindowsPath
import queue
import re
import stat
import subprocess
import threading
import time
from contextlib import contextmanager

from PIL import Image
import pen_hosts


class PenUsageLimit(Exception):
    """A service limit is not a transient document or desktop connection failure."""


def _check_usage(message):
    # Never echo remote messages, document text or account details into the panel.
    if isinstance(message, str) and "pen.dev plan usage limit has been reached" in message.lower():
        raise PenUsageLimit("Pen 额度已用完，无法读取新画板。请在 Pen 查看额度恢复时间。")


@contextmanager
def desktop(server):
    """Start the installed local desktop bridge over stdio for one capture."""
    server = pen_hosts.select_server(server)
    proc = subprocess.Popen([str(server), "--app", "desktop", "--agent", "codexCLI"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    inbox = queue.Queue()

    def reader():
        try:
            for line in proc.stdout:
                try:
                    response = json.loads(line)
                    if isinstance(response, dict) and "id" in response:
                        inbox.put(response)
                except ValueError:
                    continue
        finally:
            inbox.put(None)

    threading.Thread(target=reader, daemon=True).start()
    seq = 0

    def rpc(method, params):
        nonlocal seq
        seq += 1
        msg = dict(jsonrpc="2.0", method=method, params=params)
        if not method.startswith("notifications/"):
            msg["id"] = seq
        proc.stdin.write((json.dumps(msg) + "\n").encode())
        proc.stdin.flush()
        if "id" not in msg:
            return
        try:
            reply = inbox.get(timeout=40)
        except queue.Empty as e:
            raise TimeoutError("Pen MCP timed out. Check the desktop connection.") from e
        if reply and reply.get("id") == seq and isinstance(reply.get("error"), dict):
            _check_usage(reply["error"].get("message"))
        if not reply or reply.get("id") != seq or "error" in reply:
            raise RuntimeError("Pen MCP request failed during " + method)
        return reply["result"]

    def call(name, args):
        if name not in ("open_document", "execute", "close_document", "get_app_state"):
            raise ValueError("Unsupported tool")
        result = rpc("tools/call", dict(name=name, arguments=args))
        if result.get("isError"):
            for item in result.get("content") or ():
                if isinstance(item, dict) and item.get("type") == "text":
                    _check_usage(item.get("text"))
            raise RuntimeError("Pen could not run " + name + ". Check the saved desktop document.")
        return "\n".join(x["text"] for x in result.get("content", []) if x.get("type") == "text")

    try:
        hello = rpc("initialize", dict(protocolVersion="2025-03-26", capabilities={},
                                       clientInfo=dict(name="ae-layout-qc", version="1.3.0")))
        if hello.get("serverInfo", {}).get("name") != "pencil":
            raise RuntimeError("Unexpected MCP server identity")
        rpc("notifications/initialized", {})
        tools = {item["name"]: item["inputSchema"] for item in rpc("tools/list", {})["tools"]}
        if "execute" not in tools:
            raise RuntimeError("The installed bridge does not expose Pen execute")
        yield tools, call
    finally:
        proc.stdin.close()
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=4)
        proc.stdout.close()


def _asset_urls(value):
    if isinstance(value, list):
        for child in value:
            yield from _asset_urls(child)
    if not isinstance(value, dict):
        return
    if value.get("imports"):
        raise ValueError("Expand imported content before capture")
    if value.get("type") in ("script", "shader"):
        raise ValueError("Use local, non-executable Pen nodes")
    if "url" in value:
        yield value["url"]
    for child in value.values():
        yield from _asset_urls(child)


def _file_stamp(info):
    # On Windows stat() and fstat() can disagree on whether ctime means creation
    # or metadata change. Use the file ID to catch same-size, same-time swaps.
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def _asset_stamp(target):
    try:
        if target.resolve(strict=True) != target:
            raise ValueError("Linked or missing asset")
        info = target.stat()
    except (OSError, RuntimeError) as err:
        raise ValueError("Linked or missing asset") from err
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("Linked or missing asset")
    return _file_stamp(info)


def _asset_digest(target, stamp):
    digest = hashlib.sha256()
    with target.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        if _file_stamp(opened) != stamp:
            raise ValueError("Asset changed during scan")
        block = memoryview(bytearray(min(256 * 1024, opened.st_size + 1)))
        while count := stream.readinto(block):
            digest.update(block[:count])
    return digest.hexdigest()


def check_assets(value, folder, digests=None):
    """Check every URL. Only reuse verified image content within this scan."""
    seen = {}
    for url in _asset_urls(value):
        if not isinstance(url, str) or not url or re.search(r"[:%?#\x00-\x1f]", url):
            raise ValueError("Use relative local asset paths")
        path = PureWindowsPath(url)
        if path.anchor or ".." in path.parts:
            raise ValueError("Keep assets in the document folder")
        target = folder.joinpath(*path.parts)
        stamp = _asset_stamp(target)
        if digests is not None:
            if target not in seen:
                seen[target] = stamp, _asset_digest(target, stamp)
            original, digest = seen[target]
            if stamp != original:
                raise ValueError("Asset changed during scan")
            digests[url] = digest
    # An earlier image may have changed while we read the rest of the document.
    for target, (stamp, _) in seen.items():
        if _asset_stamp(target) != stamp:
            raise ValueError("Asset changed during scan")


def source_check(response, path, raw, assets):
    """Report late changes without undoing a published revision or rereading its bindings."""
    status, message = "current", "源稿与引用素材仍与采集版一致"
    checking = "源稿"
    try:
        if path.resolve(strict=True) != path:
            raise ValueError("Redirected source")
        if path.read_bytes() != raw:
            status, message = "changed", "源稿有新改动，已保留采集版，请核对后再次同步"
        elif assets:
            checking = "引用素材"
            current = {}
            # Only inspect URLs from the verified snapshot, never a newly edited document.
            check_assets([dict(url=url) for url in assets], path.parent, current)
            if current != assets:
                status, message = "changed", "引用素材有新改动，已保留采集版，请核对后再次同步"
    except (OSError, ValueError, RuntimeError):
        status, message = "unknown", f"{checking}无法复核，已保留采集版，请检查文件位置与读取权限"
    result = dict(response, sourceStatus=status, sourceMessage=message)
    if status != "current":
        result["message"] = message + "\n" + response["message"]
    return result


def freeze_images(root, selected, captured):
    """Keep template footage stable even when the original PNG is replaced during import."""
    media = {}
    for url, digest in selected.items():
        if captured.get(url) != digest or not re.fullmatch("[a-f0-9]{64}", digest):
            raise ValueError("Asset changed before capture")
        source = root.joinpath(*PureWindowsPath(url).parts)
        if source.suffix.lower() != ".png" or root not in source.parents or source.resolve(strict=True) != source:
            raise ValueError("Expected a local PNG asset")
        target = root / "核验" / "media" / (digest + ".png")
        if target.resolve() != target:
            raise ValueError("Unexpected link in media path")
        if target.exists():
            if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
                raise ValueError("Modified image snapshot")
        else:
            data = source.read_bytes()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("Asset changed during capture")
            target.parent.mkdir(parents=True, exist_ok=True)
            stream = target.open("xb")
            try:
                with stream:
                    stream.write(data)
            except OSError:
                # A partial file under this content hash would block every retry.
                target.unlink(missing_ok=True)
                raise
        media[url] = target.relative_to(root).as_posix()
    return media


def board_nodes(tree, selected, instances=False):
    frames = []
    for node in tree["children"]:
        items = node.get("children", []) if node["type"] == "page" else [node]
        frames.extend(n for n in items if n["type"] == "frame" and
                      (selected is None or n["id"] == selected))
    if len(frames) != 1:
        raise ValueError("Specify one top-level frame with --board ID")
    board = frames[0]["id"]
    if (not isinstance(board, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", board)
            or re.fullmatch(r"(?i:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])", board)):
        raise ValueError("Unsafe frame ID for PNG export")
    nodes = {}

    def walk(node, parent):
        key = node["id"]
        if not isinstance(key, str) or not key or key in nodes or (not instances and node["type"] == "ref"):
            raise ValueError("Use unique IDs and expand component instances before capture")
        nodes[key] = {k: v for k, v in node.items() if k != "children"}
        nodes[key]["parent"] = parent
        for child in node.get("children", []):
            walk(child, key)

    walk(frames[0], None)
    return board, nodes


def measure(raw, nodes):
    rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
    if len(rows) != len(nodes) or {r[0] for r in rows} != set(nodes):
        raise ValueError("Save the active board and verify the node IDs")
    for key, parent, bounds, problem, content, size, gap in rows:
        node = nodes[key]
        if problem or (node["parent"] is not None and node["parent"] != parent):
            raise ValueError("Layout or parent conflict at " + key)
        for field in ("x", "y", "width", "height"):
            value = bounds.get(field) if isinstance(bounds, dict) else None
            if type(value) not in (float, int) or not math.isfinite(value):
                raise ValueError("Missing resolved bounds at " + key)
        for field, value in [("content", content), ("fontSize", size), ("gap", gap)]:
            if node.get(field) != value:
                raise ValueError("Save Pen changes before capture at " + key)
        node["bounds"] = bounds


def reference_scale(board):
    """Resolve half-pixel edges on a 2x grid when the export fits our paint budget."""
    b = board["bounds"]
    sw = board.get("strokeWidth", 1)
    if (board.get("stroke") and board.get("strokeAlignment", "center") == "center"
            and type(sw) in (int, float) and sw > 0 and sw % 2 == 1
            and max(b["width"], b["height"]) <= 4096 and b["width"] * b["height"] <= 4_000_000):
        return 2
    return 1


def reference_png(path, bounds, board=None, *, scale=1):
    """Check the whole image here. Compare individual assets during pixel QC."""
    if path.resolve() != path:
        raise ValueError("Unexpected link in export path")
    image = path.read_bytes()
    if not image.startswith(b"\x89PNG\r\n\x1a\n") or not image.endswith(b"IEND\xaeB\x60\x82"):
        raise ValueError("Incomplete PNG export")
    width, height = bounds["width"], bounds["height"]
    with Image.open(BytesIO(image), formats=["PNG"]) as frame:
        actual = frame.size
        frame.verify()
    size = int(width), int(height)
    if size != (width, height) or min(size) <= 0:
        raise ValueError(f"画板需使用整数像素，当前为 {width} × {height}")
    expected = (size[0] * scale, size[1] * scale)
    with Image.open(BytesIO(image), formats=["PNG"]) as frame:
        rgba = frame.convert("RGBA")
        if actual != expected:
            # Pen includes the outer half of a centred stroke on each edge.
            # Only accept a symmetric, exactly explained overhang. Keep 1:1 scale.
            root = board or {}
            sw = root.get("strokeWidth", 1)
            align = root.get("strokeAlignment", "center")
            line = root.get("stroke")
            if (not isinstance(line, str) or not line.startswith("#") or root.get("effect")
                    or type(sw) not in (int, float) or not 0 < sw <= min(size) or int(sw) != sw
                    or align not in ("center", "outer")
                    or actual[0] - expected[0] != actual[1] - expected[1]
                    or actual[0] - expected[0] != scale * sw * (2 if align == "outer" else 1)):
                raise ValueError(f"导出图 {actual[0]} × {actual[1]} 与画板 {width} × {height} 不符，"
                                 f"请检查顶层描边、阴影和 {scale}x 导出范围。")
            pad = (actual[0] - expected[0]) / 2
            box = (pad, pad, expected[0] + pad, expected[1] + pad)
            rgba = (rgba.crop(box) if pad.is_integer() else
                    rgba.resize(expected, Image.Resampling.BILINEAR, box=box))
        if scale != 1:
            rgba = rgba.resize(size, Image.Resampling.BOX)
        if actual != size:
            output = BytesIO()
            rgba.save(output, "PNG")
            image = output.getvalue()
        extrema = rgba.getextrema()
        if extrema[-1][1] == 0 or all(lo == hi for lo, hi in extrema):
            raise ValueError("Blank PNG export. Check the board in Pen.")
    return image


def capture(file, revision, selected=None, server=None, *, snapshot_assets=None):
    if not re.fullmatch(r"[A-Z][0-9]{2}", revision):
        raise ValueError("Use a revision like V01")
    doc = Path(file).absolute()
    if doc.suffix.lower() != ".pen" or str(doc).startswith(("\\\\", "//")) or doc.resolve(strict=True) != doc:
        raise ValueError("Use a local .pen file without links or parent traversals")
    raw = doc.read_bytes()
    tree = json.loads(raw)
    assets = {}
    check_assets(tree, doc.parent, assets)
    board, nodes = board_nodes(tree, selected)
    out = doc.parent / "核验"
    stage = doc.parent / "work" / revision
    layout = out / (revision + "_layout.json")
    reference = out / (revision + "_Pen.png")
    for path in (stage, layout, reference):
        if path.exists() or path.resolve() != path:
            raise FileExistsError(path)
    uri = doc.as_uri()
    with desktop(server) as (tools, call):
        if "open_document" in tools:
            call("open_document", {"uri": uri})

        def execute(label, js):
            result = call("execute", dict(uri=uri, description=label, input=js))
            return result.partition("## Print output")[2].strip()

        js = ("Get(%s,(n,c)=>Print(JSON.stringify([n.id,c.parentCtx?.node.id||null,"
              "c.bounds,c.problems||null,n.content??null,n.fontSize??null,n.gap??null])),"
              "{resolveVariables:true,resolveInstances:true})") % json.dumps(board)
        deadline = time.monotonic() + 10
        while True:
            try:
                values = execute("Measure saved board", js)
                if not values:
                    raise RuntimeError("Open and save the target file in Pen desktop")
                break
            except RuntimeError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.5)
        measure(values, nodes)
        if doc.read_bytes() != raw:
            raise ValueError("Document changed during capture")
        stage.mkdir(parents=True)
        execute("Export reference at 1x", 'Export([%s],"png","./work/%s",{scale:1})'
                % (json.dumps(board), revision))
        deadline = time.monotonic() + 5
        while True:
            try:
                image = reference_png(stage / (board + ".png"), nodes[board]["bounds"], nodes[board])
                break
            except (ValueError, OSError):
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.25)
    if doc.read_bytes() != raw:
        raise ValueError("Document changed during capture")
    current = {}
    check_assets(tree, doc.parent, current)
    if current != assets:
        raise ValueError("Image changed during capture")
    data = dict(revision=revision, board=board, assets=assets, source=hashlib.sha256(raw).hexdigest(),
                nodes=list(nodes.values()))
    if snapshot_assets:
        data["media"] = freeze_images(doc.parent, snapshot_assets, assets)
    out.mkdir(exist_ok=True)
    with reference.open("xb") as stream:
        stream.write(image)
    with layout.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=1, allow_nan=False)
    return layout


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("revision")
    parser.add_argument("--board", help="Top-level frame ID. Required for multiple frames.")
    parser.add_argument("--server", type=Path, help="Absolute path to the trusted Pen desktop MCP executable")
    args = parser.parse_args()
    print(capture(args.file, args.revision, args.board, args.server))
