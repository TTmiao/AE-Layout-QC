"""Local .pen tools for Codex. Run through the dedicated Python environment over stdio."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import secrets
import sys
import time

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    import anyio
    sys.path.insert(0, str(HERE))

import pen_batch
import pen_canvas
import pen_local
from pen_artwork import index_board
from pen_bridge import require
from pen_capture import check_assets
from pen_mapping import boards
from pen_scene import compile_scene, digest, font_key, num
from pen_sync import safe


def _path(root, name, extensions=(".pen",)):
    path = Path(name)
    require(path.is_absolute() and path.drive == root.drive and path.is_relative_to(root)
            and ".." not in path.parts and ":" not in str(path)[2:]
            and path.suffix.lower() in extensions, "请选择授权目录中的绝对路径")
    require(safe(path).is_file(), "文件不存在或路径包含链接")
    if path.name == "input.pen" and path.parent.name == "pen" and re.fullmatch(r"V\d\d", path.parent.parent.name):
        if path.parents[2].name == "work":
            require(path.parents[3].is_relative_to(root), "快照所在工程超出授权目录")
    return path


def _read(root, file, expected=None):
    path = _path(root, file)
    require(path.stat().st_size <= 64 * 1024 * 1024, "请将超过 64 MB 的稿件分开处理")
    raw = path.read_bytes()
    doc = pen_local.document(raw)
    assets = {}
    check_assets(doc, path.parent, assets)
    stamp = digest([hashlib.sha256(raw).hexdigest(), assets])
    if expected is not None:
        require(stamp == expected, "稿件或引用素材已变化，请先重新读取")
    return path, raw, doc, assets, stamp


def _board(root, file, board, offset=0, limit=100, fresh=False):
    path, raw, doc, assets, stamp = _read(root, file)
    require(0 <= offset and 1 <= limit <= 300, "分页数量必须在 1 到 300 之间")
    if fresh:
        idx = index_board(doc, board)[1]
        data, _, _ = pen_local._direct(idx, pen_local.sha(raw), assets, doc, path.parent)
        route = "直读"
    else:
        data, _, _, route = pen_local.plan(path, raw, doc, [board], assets)[board]
    scene = compile_scene(data)
    nodes = scene["nodes"]
    faces = {font_key(n["face"]): n["face"] for n in nodes if n["kind"] == "text"}
    rows = [dict(id=n["id"], origin=n["origin"], parent=n["parent"], kind=n["kind"],
                 bounds=n["b"], text=n.get("text", "")[:1000], art=n.get("art", {}).get("reason"),
                 effects=sorted(n["fx"])) for n in nodes[offset:offset + limit]]
    return dict(revision=stamp, board=board, route=route, width=scene["width"], height=scene["height"],
                count=len(nodes), kinds=dict(Counter(n["kind"] for n in nodes)), fonts=faces,
                appearance=data["appearance"], warnings=data.get("localWarnings", []),
                layers=rows, nextOffset=offset+limit if offset+limit < len(nodes) else None)


def _edit(root, file, board, revision, edits):
    path, raw, doc, assets, _ = _read(root, file, revision)
    require(1 <= len(edits) <= 256, "每次只接受 1 至 256 处修改")
    index = index_board(doc, board)[1]
    def update(node):
        key = node["id"]
        if key in edits:
            values = edits[key]
            require(isinstance(values, dict) and values and key in index and node["type"] != "ref",
                    "请选择原稿中的直接节点")
            for k, value in values.items():
                require(not str(node.get(k, "")).startswith("$"), "请在变量定义中修改绑定值")
                if k == "content":
                    require(node["type"] == "text" and isinstance(node.get("content"), str)
                            and isinstance(value, str) and not value.startswith("$")
                            and 0 < len(value) <= 10000 and "\0" not in value, "仅支持普通文字")
                elif k == "fill":
                    require(isinstance(value, str) and re.fullmatch(r"#[a-fA-F0-9]{6}(?:[a-fA-F0-9]{2})?", value)
                            and isinstance(node.get(k), str), "仅支持纯色填充")
                elif k in ("x", "y", "width", "height", "fontSize", "cornerRadius"):
                    num(value, k, -1e6 if k in ("x", "y") else 0)
                    if k in ("x", "y") and index[key]["parent"]:
                        parent = index[index[key]["parent"]]
                        require(parent.get("layout") == "none" or parent["type"] == "group"
                                or node.get("layoutPosition") == "absolute", "自动布局的坐标由父容器决定")
                else:
                    raise ValueError("不支持的修改字段")
                node[k] = value
        for child in node.get("children", []):
            update(child)
    require(edits.keys() <= index.keys(), "目标节点不在此画板内")
    top = [child for page in doc["children"] for child in
           (page.get("children", []) if page["type"] == "page" else [page]) if child["id"] == board]
    require(len(top) == 1, "画板 ID 不唯一")
    update(top[0])
    out = (json.dumps(doc, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf8")
    pen_local.plan(path, out, doc, [board], assets)
    dest = safe(path.with_name(path.stem + "-local-" + secrets.token_hex(4) + ".pen"))
    _read(root, file, revision)
    with dest.open("xb") as stream:
        stream.write(out)
    require(dest.read_bytes() == out, "副本核验失败")
    return dict(copy=str(dest), revision=digest([pen_local.sha(out), assets]), edited=len(edits))


def build(root):
    # Load native rendering libraries before the SDK starts its blocking stdin reader.
    import pen_paints
    import pen_offline_layout
    from mcp.server.fastmcp import FastMCP
    from mcp.types import ToolAnnotations
    root = safe(Path(root))
    require(root.is_absolute() and root.is_dir() and root.parent != root, "请指定本地项目目录")
    server = FastMCP("Pen Local")
    read = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
    write = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False)

    @server.tool(annotations=read)
    def pen_boards(file: str) -> dict:
        """列出本地 .pen 绝对路径内的画板。revision 同时校验稿件和关联图片。"""
        _, _, doc, assets, stamp = _read(root, file)
        return dict(revision=stamp, boards=boards(doc), images=len(assets))

    @server.tool(annotations=read)
    def pen_inspect(file: str, board: str, offset: int = 0, limit: int = 100, fresh: bool = False) -> dict:
        """解析本地布局、组件、文字、字体及效果。fresh 忽略历史缓存。每页最多 300 层。"""
        return _board(root, file, board, offset, limit, fresh)

    @server.tool(annotations=read)
    def pen_changes(file: str, revision: str, wait_seconds: int = 0) -> dict:
        """检查保存稿及关联图片变化，可等候 0 至 20 秒。结束后不进行后台监控。"""
        require(0 <= wait_seconds <= 20, "等待时长超限")
        end = time.monotonic() + wait_seconds
        while True:
            stamp = _read(root, file)[4]
            if stamp != revision or time.monotonic() >= end:
                return dict(revision=stamp, changed=stamp != revision)
            time.sleep(.5)

    @server.tool(annotations=write)
    def pen_edit_copy(file: str, board: str, revision: str, edits: dict[str, dict]) -> dict:
        """按原始节点 ID 编辑普通文字 content、字号 fontSize、纯色 fill、x/y、宽高或圆角。仅另存新副本。"""
        return _edit(root, file, board, revision, edits)

    @server.tool(annotations=write)
    def ae_import_boards(file: str, revision: str, board: str = "", project: str = "", font_map: str = "") -> dict:
        """导入全部或指定画板到 AE 工程副本。空工程留空 project，已有工程提供绝对路径。保留同 ID 合成。
        字体替换只用获准的 pen_inspect 字体键，格式为 键=inter,键=yahei，也支持 arial。"""
        path = _read(root, file, revision)[0]
        if project:
            _path(root, project, (".aep", ".aepx"))
        return pen_batch.run("append" if board else "batch", path, board=board or None,
                             project=project, local=True, font_map=font_map, expected_source=revision)

    @server.tool(annotations=write)
    def ae_sync_board(file: str, board: str, revision: str, font_map: str = "") -> dict:
        """同步单画板并重开核验，保留图层和动效。首次需要空工程，更新需使用此前的单板工程。"""
        path = _read(root, file, revision)[0]
        return pen_canvas.run("sync", path, board=board, local=True, font_map=font_map, expected_source=revision)

    @server.tool(annotations=write)
    def ae_return_copy(file: str, board: str, revision: str) -> dict:
        """将单板 AE 工程中已保存的支持项回传至新 .pen 副本。不改原稿，不打开 Pen。"""
        path = _read(root, file, revision)[0]
        return pen_canvas.run("pull", path, board=board, open_copy=False, expected_source=revision)

    return server


def offline(event, args):
    # The MCP process may use local pipes. It must not open network connections or start Pen.
    if event in ("socket.connect", "socket.getaddrinfo", "socket.sendto", "os.startfile", "os.system"):
        raise PermissionError("本地 MCP 禁止联网及外部打开")
    if event == "subprocess.Popen":
        name = Path(str(args[0])).name.casefold()
        if "pencil" in name or "pen.dev" in name or name in ("pen.exe", "pen", "pen-mcp.exe"):
            raise PermissionError("禁止启动 Pen")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    args = parser.parse_args()
    app = build(args.root)

    async def serve():
        # Windows creates the event loop's private socket pair before serving requests.
        sys.addaudithook(offline)
        await app.run_stdio_async()

    anyio.run(serve)
