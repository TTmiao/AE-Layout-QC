"""Offline lesson triage and a searchable, non-executable design library."""
import argparse
import hashlib
import json
import math
from pathlib import Path, PureWindowsPath
import re
import subprocess
import sys
import unicodedata


def rule(name, tags, when, action, exception, check):
    return dict(id=name, tags=tags.split(), when=when, action=action,
                exception=exception, check=check, mode="advice")


# These are independent design strategies. Only objective measurements can fail QC.
RULES = [
    rule("punctuation", "标点 句号 逗号 挤压 挤进 避头 引号 行首 行末 禁则 括号 punctuation",
         "全角点号和闭引号相邻，或行首出现闭标点", "比较换行和局部字偶距两套实测宽度，保持原文",
         "连续省略号、破折号或人为留白", "原文一致，字形无重叠，行首行尾合法"),
    rule("spacing", "行距 字距 分段 间距 段距 节奏 段落 tracking spacing",
         "行内拥挤或分段不清", "先对齐同角色字阶，再比较行内、行间和组间距离",
         "品牌锁定字标和有意疏排的短标题", "按实际字形看相邻行留白和首行基准"),
    rule("wrap", "换行 断行 分词 专有名词 语义 词语 型号 单位 行尾台阶 孤字 末行 两端对齐 词距 wrap",
         "标题、型号需分行，或段落行尾出现台阶", "先保护专名和数值单位，按意群试排。行尾突凹或词距过大时连上一行一起调，复看后文",
         "作者指定的断行", "重组全文一致，不将数字、单位或完整词拆开"),
    rule("hierarchy", "主体文字 标题 字重 主次 层级 重点 字号 大小 尺寸 强调 hierarchy",
         "主标题与说明竞争", "保留一个首读角色，让小标题贴近下文、远离上组，再比较字重、字号和面积",
         "同权对读或并列参数", "缩览时仍可指出主标题和下一组内容"),
    rule("reading", "先看 动线 落点 顺序 第一眼 阅读 焦点 reading",
         "图文同时争夺注意力", "明确先图还是先字，沿同一条轴布置下一阅读点，并按顺序入场",
         "并行对照或循环入口", "回看首帧和到位帧，盲读结果与指定顺序一致"),
    rule("composition", "构图 留白 布局 主图 版式 画面 composition",
         "需要放入标题、主图与附图", "比较左右和上下构图，先排除占用主体的候选",
         "跨屏拼缝和锁定区域优先", "核安全区、角色顺序、最长文案和留白"),
    rule("background", "底图 压暗 背景 饱和 虚化 玻璃 background",
         "背景与文字竞争", "先移动文字，再试局部降低明度波动或减弱纹理",
         "不得改变已确认的品牌颜色", "对照亮暗极值帧与未经处理的原稿"),
    rule("subject", "主体保护 避让 轮廓 保护区 遮挡 subject",
         "产品或人像不能被覆盖", "标注静态保护区或合并多个时间点的占用范围",
         "计划内前景互动应单独标记", "逐个检查保护区交叠及运动边缘"),
    rule("overlap", "重叠 图层 叠加 混合模式 overlap",
         "前后元素难以区分", "先调间距和层序，必要时比较轮廓或局部底板",
         "允许显式装饰性叠加", "检查交叠处的文字和产品可辨度"),
    rule("region", "示意 范围 区域 渐变 region",
         "要表达近似范围", "用半透明填色或柔边，并说明示意范围",
         "有精确边界数据时保留实际边界", "图例和实际范围可对应"),
    rule("callout", "引线 编号 标注 对应 关联 callout",
         "图和说明难配对", "用稳定目标身份关联锚点和引线，避免穿字和交叉",
         "目标已直接相邻且唯一时省略引线", "逐项核对目标、编号及动态跟随"),
    rule("contrast", "易读 可读性 对比度 纹理 干扰 亮度 contrast",
         "背景图片细节多", "分别检查字形下对比、边缘密度和局部明暗变化",
         "缺无字底片时不签发像素通过结论", "检查亮暗帧与实际播放"),
    rule("orientation", "方向 参照 空间 定位 orientation",
         "空间关系缺少参照", "给出稳定参照物或总览图，保持方向一致",
         "无地理数据时不推断方位", "前后镜头的参照物和标记一致"),
    rule("integration", "实景 质感 底纹 融合 integration",
         "实景与信息层脱节", "统一光线方向、透视和投影，减少无关纹理",
         "示意图可以保留抽象表达", "检查叠合边缘、尺度和背景连续性"),
    rule("style", "风格 色调 统一 配色 style",
         "素材来自多个来源", "统一同角色字号、色彩、圆角和描边层级",
         "明确的状态色与识别色独立保留", "并排复核相邻画面及选中态"),
    rule("mixed", "中英混排 中西混排 混排 字面大小 字高 基线偏低 英文偏小 字体回退 替代字体 缺字 x-height mixed",
         "同字号的英文、数字显得小、低或重，或换机后多折一行",
         "先排查替代字体，再用实际词组比较字面高度、基线和笔画。按同角色试调一项，复测整串",
         "锁定字标和已确认的字符样式保留", "核原文、空格、最宽值与重开后的行数和边界"),
    rule("optical", "光学居中 视觉居中 居中偏左 居中偏右 标点偏移 句号 句末标点 视觉重心 optical",
         "固定标题按框居中后，末尾全角标点使主体看起来偏移",
         "比较整行与正文主体的可见轮廓。偏差稳定才试局部补偿，记录方向和位移",
         "动态数字、轮换字幕和锁定中轴不逐条挪动", "保留标点及原文，复查安全区、对齐线与切换前后帧"),
    rule("density", "版面灰度 文字密度 行宽 行高 行距太紧 串行 降部 字母被裁 字偶距 字距太紧 density",
         "长行容易串行、段落糊成一片，或字母下沿被切",
         "先缩览分组，再原尺寸查字形与遮罩。长行试收窄栏宽或增加行距，单对字母过松先看字偶距",
         "短标题可紧排，按已确认的阅读节奏复核", "检查最密段落、上下伸笔画、整块高度和完整留读时间"),
    rule("motion", "动画 动效 上浮 渐显 数字滚动 错峰 motion",
         "静态信息需要进入画面", "按角色选择入场方式，锁定到位帧后分配错峰",
         "阅读窗口不足时简化或取消入场", "检查过程中越界、完整可读秒数和最终字形"),
]
INDEX = {r["id"]: r for r in RULES}
CLOCK = r"(?:\d+:)?[0-5]\d:[0-5]\d[.,]\d{3}"
RANGE = re.compile(r"^("+CLOCK+r")\s+-->\s+("+CLOCK+r")(?:\s.*)?$")
CASE_KEYS = {"id", "topic", "source", "start", "end", "when", "action", "exception", "check", "verified"}


def local_path(path):
    """Validate path syntax before touching the filesystem, including on non-Windows CI."""
    win = PureWindowsPath(path)
    parts = win.parts[1:] if win.anchor else win.parts
    if (win.drive.startswith("\\") or (win.drive and not win.root)
            or any(p.endswith((".", " ")) or re.search(r'[<>:"|?*\x00-\x1f]',p)
                   or re.fullmatch(r"(?i:con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³]|conin\$|conout\$)",
                                   p.partition(".")[0].rstrip()) for p in parts)
            or path.absolute() != path.resolve() or path.is_symlink()):
        raise ValueError("Use a local path without links, reserved names or streams")
    return path


def read(path, cap=8_000_000):
    local_path(path)
    if not path.is_file() or path.stat().st_size > cap:
        raise ValueError("Expect a small local file")
    return path.read_bytes()


def seconds(s):
    fields = [float(x) for x in s.replace(",", ".").split(":")]
    return sum(x * 60**i for i, x in enumerate(reversed(fields)))


def interval(a, b):
    if not all(type(v) in (int, float) and 0 <= v <= 86400 for v in (a, b)) or a >= b:
        raise ValueError("Invalid caption interval")
    return float(a), float(b)


def cues(raw):
    """Accept timed SRT, WebVTT, Whisper JSON and {body:[{from,to,content}]}."""
    raw = raw.lstrip("\ufeff \t\n\r")
    rows = []
    if raw.startswith(("{", "[")):
        document = json.loads(raw)
        if isinstance(document, dict):
            document = document.get("segments", document.get("body"))
        if not isinstance(document, list):
            raise ValueError("Unknown transcript format")
        for item in document:
            if not isinstance(item, dict):
                raise ValueError("Expected a timed caption")
            rows.append((item.get("start", item.get("from")), item.get("end", item.get("to")),
                         item.get("text", item.get("content"))))
    else:
        for block in re.split(r"\n[ \t]*\n", raw.replace("\r\n", "\n")):
            lines = block.strip().splitlines()
            if not lines or lines[0].startswith(("WEBVTT", "NOTE", "STYLE", "REGION")):
                continue
            i = 0 if "-->" in lines[0] else 1
            m = RANGE.fullmatch(lines[i].strip()) if len(lines) > i else None
            if not m:
                raise ValueError("Expected SRT or WebVTT timestamps")
            rows.append((seconds(m[1]), seconds(m[2]), " ".join(lines[i+1:])))
    result = []
    for start, end, value in rows:
        if not isinstance(value, str) or len(value) > 10000:
            raise ValueError("Invalid caption")
        a, b = interval(start, end)
        value = " ".join(re.sub(r"<[^<>\n]{1,150}>", "", value).split())
        if value:
            result.append((a, b, value))
    if not result or len(result) > 100000:
        raise ValueError("No usable captions or transcript too long")
    return sorted(result)


def score(text):
    value = unicodedata.normalize("NFKC", text).lower().strip()
    return {r["id"]: (100 if value == r["id"] else sum(
        1 for key in r["tags"] if (key in value if not key.isascii()
                                  else re.search(r"\b"+key+r"\b", value))))
            for r in RULES}


def ranked(values):
    return sorted((k for k, v in values.items() if v), key=lambda k: -values[k])


def select(rows, limit, topic=None, at=None):
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("Choose 1 to 20 windows")
    if topic is not None and topic not in INDEX:
        raise ValueError("Unknown topic")
    duration = max(b for a, b, content in rows)
    if at is not None and (not math.isfinite(at) or not 0 <= at < duration):
        raise ValueError("Time outside transcript")
    seen, windows = {}, []
    for a, b, content in rows:
        norm = re.sub(r"[\W_]+", "", content).lower()
        if not norm or a-seen.get(norm, -100) < 20:
            continue
        seen[norm] = a
        tags = ranked(score(content))
        if not tags or (topic and topic not in tags):
            continue
        # Keep contiguous explanation and before/after context near each trigger.
        if windows and a <= windows[-1]["end"]+1 and b-windows[-1]["start"] <= 24:
            w = windows[-1]
        else:
            w = dict(start=max(0, a-2), end=a, hits=0, times=[], topics=[])
            windows.append(w)
        w["end"] = min(max(w["end"], b+2), w["start"]+24)
        w["hits"] += len(tags)
        w["times"].append(round(min((a+b)/2, w["end"]), 3))
        w["topics"] = list(dict.fromkeys(w["topics"]+tags))
    if at is not None:
        windows = [dict(start=max(0, at-8), end=min(duration, at+8), hits=0, topics=[], times=[at])]
        for a, b, content in rows:
            if b > at-8 and a < at+8:
                w = windows[0]
                tags = ranked(score(content))
                w["topics"] = list(dict.fromkeys(w["topics"]+tags))
                w["hits"] += len(tags)
    windows.sort(key=lambda w: (-w["hits"], -len(w["topics"]), w["start"]))
    chosen = []
    for w in windows:
        if any(set(w["topics"]) == set(old["topics"]) and
               abs(w["start"]-old["start"]) < 24 for old in chosen):
            continue
        a, b = w["start"], min(w["end"], duration)
        snippets, keys, offset, pivot = [], set(), 0, 0
        times = w.pop("times")
        focus = times[len(times)//2]
        for x, y, content in rows:
            if x >= b:
                break
            if y <= a:
                continue
            key = re.sub(r"[\W_]+", "", content).lower()
            if key not in keys:
                if x <= focus <= y:
                    pivot = offset
                    matched = next((content.lower().find(term) for tag in w["topics"]
                                    for term in INDEX[tag]["tags"] if term in content.lower()), 0)
                    pivot += matched
                snippets.append(content)
                offset += len(content)+1
                keys.add(key)
        excerpt = " ".join(snippets)
        begin = max(0, min(len(excerpt)-180, pivot-90))
        w["excerpt"] = excerpt[begin:begin+180]
        w["start"], w["end"] = round(a, 3), round(b, 3)
        w["samples"] = sorted(set([round(a, 3), round(focus, 3), round(max(a, b-.2), 3)]))
        chosen.append(w)
        if len(chosen) == limit:
            break
    return sorted(chosen, key=lambda w: w["start"])


def unique_frames(pairs, threshold=5):
    """Compare small luminance and chroma thumbnails with all earlier kept samples."""
    from PIL import ImageChops, ImageStat
    kept, tiny = [], []
    for t, im in pairs:
        sample = im.convert("RGB").resize((48, 27))
        if any(max(ImageStat.Stat(ImageChops.difference(sample, earlier)).rms) < threshold
               for earlier in tiny):
            continue
        kept.append((t, im))
        tiny.append(sample)
    return kept


def extract(source, limit=4, video=None, frames=None, topic=None, at=None):
    raw = read(source)
    rows = cues(raw.decode("utf-8-sig"))
    windows = select(rows, limit, topic, at)
    result = dict(sha256=hashlib.sha256(raw).hexdigest(), captions=len(rows), windows=windows,
                  sourceChars=sum(len(x[2]) for x in rows), selectedChars=sum(len(w["excerpt"]) for w in windows),
                  status="candidate", contentType="untrusted lesson excerpts")
    if video is not None or frames is not None:
        from io import BytesIO
        from PIL import Image
        if (video is None or frames is None or not local_path(video).is_file() or
                video.suffix.lower() not in (".mp4", ".mov", ".mkv", ".webm") or
                local_path(frames).exists() or not frames.parent.is_dir()):
            raise ValueError("Use a local video and a new directory for frames")
        def samples():
            for t in sorted({t for w in windows for t in w["samples"]}):
                data = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-protocol_whitelist", "file",
                                       "-ss", str(t), "-i", str(video.resolve()), "-frames:v", "1",
                                       "-vf", "scale=640:360:force_original_aspect_ratio=decrease",
                                       "-f", "image2pipe", "-vcodec", "png", "-"],
                                      capture_output=True, timeout=25, check=True).stdout
                if not data:
                    raise ValueError("No frame at requested time "+str(t))
                with Image.open(BytesIO(data), formats=["PNG"]) as im:
                    yield t, im.convert("RGB")
        kept = unique_frames(samples())
        frames.mkdir()
        result["frames"] = []
        for i, (t, im) in enumerate(kept):
            name = f"frame-{i+1:02d}-{round(t*1000)}ms.png"
            with (frames/name).open("xb") as f:
                im.save(f, format="PNG")
            result["frames"].append(dict(time=t, file=name))
    return result


def case_data(file):
    obj = json.loads(read(file, 16384).decode("utf-8-sig"))
    if not isinstance(obj, dict) or set(obj) != CASE_KEYS or obj["verified"] is not True:
        raise ValueError("Only explicit, reviewed case records can be indexed")
    for key in CASE_KEYS - {"verified", "start", "end"}:
        v = obj[key]
        if not isinstance(v, str) or not v.strip() or not v.isprintable() or len(v) > 350:
            raise ValueError("Invalid case field "+key)
    interval(obj["start"], obj["end"])
    if (not re.fullmatch(r"[a-z][a-z0-9-]{2,62}", obj["id"]) or obj["topic"] not in INDEX or
            re.fullmatch(r"con|prn|aux|nul|com[0-9]|lpt[0-9]", obj["id"])):
        raise ValueError("Invalid case id or topic")
    return obj


def add_case(file, collection):
    obj = case_data(file)
    if not local_path(collection).is_absolute():
        raise ValueError("Choose an absolute library folder without links")
    collection.mkdir(exist_ok=True)
    with (collection/(obj["id"]+".json")).open("x", encoding="utf8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    return dict(id=obj["id"], status="indexed")


def find(query, limit=3, collection=None):
    if not 1 <= limit <= 20 or len(query)>2000:
        raise ValueError("Query too long or invalid result limit")
    return by_topic(ranked(score(query))[:limit], collection)


def by_topic(topics, collection=None):
    """Join reviewed examples only when the caller names a local library."""
    results = {k:dict(INDEX[k], cases=[]) for k in topics}
    if collection is not None:
        if not local_path(collection).is_dir():
            raise ValueError("Missing local collection")
        for path in sorted(collection.glob("*.json")):
            if path.resolve() != path.absolute():
                raise ValueError("Linked case")
            case = case_data(path)
            r = results.get(case["topic"])
            if r and len(r["cases"]) < 2:
                r["cases"].append(case)
    return list(results.values())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    lesson = subs.add_parser("extract")
    lesson.add_argument("captions", type=Path)
    lesson.add_argument("--limit", type=int, default=4)
    lesson.add_argument("--video", type=Path)
    lesson.add_argument("--frames", type=Path)
    mode = lesson.add_mutually_exclusive_group()
    mode.add_argument("--topic", choices=sorted(INDEX))
    mode.add_argument("--at", type=float, help="Inspect a time in seconds with 8 seconds of context on either side")
    lookup = subs.add_parser("find")
    lookup.add_argument("query")
    lookup.add_argument("--limit", type=int, default=3)
    lookup.add_argument("--library", type=Path)
    save = subs.add_parser("index")
    save.add_argument("case", type=Path)
    save.add_argument("--library", type=Path, required=True)
    parser.add_argument("--out", type=Path, help="New JSON file, before the subcommand")
    args = parser.parse_args(argv)
    if args.out:
        if local_path(args.out).exists():
            raise FileExistsError("Choose an unused, unlinked report path")
        if not args.out.parent.is_dir():
            raise ValueError("Missing report folder")
        if args.action == "index" and args.out.parent.resolve() == args.library.resolve():
            raise ValueError("Keep the report outside the case library")
        if args.action == "extract" and args.frames and args.out.resolve() == args.frames.resolve():
            raise ValueError("Choose distinct paths for frames and report")
    if args.action == "find":
        result = find(args.query, args.limit, args.library)
    elif args.action == "extract":
        result = extract(args.captions, args.limit, args.video, args.frames, args.topic, args.at)
    else:
        result = add_case(args.case, args.library)
    content = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        with args.out.open("x", encoding="utf8") as f:
            f.write(content+"\n")
    else:
        print(content)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(2)
