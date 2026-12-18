"""Audit the sampled entrances of AE panel rows, without touching the project."""
import argparse
import json
import math
import sys
from itertools import combinations
from pathlib import Path


def number(v):
    return type(v) in (float, int) and math.isfinite(v)


def rect(v):
    return (isinstance(v, list) and len(v) == 4 and all(map(number, v))
            and v[0] < v[2] and v[1] < v[3])


def record(code, at, **info):
    return dict(code=code, at=at, **info)


def sample_row(row, panel, cfg, fps, at, result):
    """Time keys count output frames from the start of this panel."""
    unknown = result["unverified"]
    issues = result["issues"]
    start, bounds = panel["start"], panel["bounds"]
    motion = row["motion"]
    samples = motion.get("samples")
    if not isinstance(samples, list) or not samples:
        unknown.append(record("samples.missing", at))
        return {}, None
    frames = {}
    visible = None
    events = {}
    prev = None
    for sample in samples:
        if (not isinstance(sample, list) or len(sample) != 6 or not all(map(number, sample))
                or not 0 <= sample[5] <= 100):
            unknown.append(record("samples.invalid", at))
            return {}, None
        time, l, t, r, b, alpha = sample
        f = (time - start) * fps
        key = round(f)
        if abs(f - key) > 0.05 or (prev is not None and key <= prev):
            unknown.append(record("samples.grid", at, time=time))
            return {}, None
        prev = key
        frames[key] = sample
        if alpha > cfg["visibleOpacity"]:
            if visible is None:
                visible = time
            if r <= l or b <= t:
                events.setdefault("visible.empty", time)
            if max(bounds[0]-l, bounds[1]-t, r-bounds[2], b-bounds[3]) > cfg["tolerance"]:
                events.setdefault("visible.outside", time)
        elif visible is not None:
            events.setdefault("visible.lost", time)
        if time >= motion["end"] - 0.05 / fps:
            if alpha <= cfg["visibleOpacity"]:
                events.setdefault("final.hidden", time)
            if max(abs(a-b) for a, b in zip(sample[1:5], row["frame"])) > cfg["tolerance"]:
                events.setdefault("final.position", time)
    for code, time in events.items():
        issues.append(record(code, at, time=time))
    result["stats"]["samples"] += len(frames)
    return frames, visible


def check_panel(panel, rows, cfg, result):
    pid = str(panel["id"])
    issues, unknown = result["issues"], result["unverified"]
    if not rows:
        unknown.append(record("rows.missing", pid))
        return
    if (not all(number(panel.get(k)) for k in ("fps", "start", "end"))
            or not rect(panel.get("bounds")) or panel["fps"] <= 0
            or panel["start"] >= panel["end"]):
        unknown.append(record("panel.metadata", pid))
        return
    fps, start, end = panel["fps"], panel["start"], panel["end"]
    deadline = panel.get("deadline")
    if not number(deadline):
        unknown.append(record("deadline.missing", pid))
        deadline = end
    if deadline <= start or deadline > end + 0.05 / fps:
        issues.append(record("deadline.window", pid, actual=deadline, expected=[start, end]))

    valid = []
    for row in rows:
        at = f"{pid}/{row['id']}"
        motion = row.get("motion")
        if (not isinstance(motion, dict) or not rect(row.get("frame"))
                or not all(number(motion.get(k)) for k in ("start", "end"))):
            unknown.append(record("motion.metadata", at))
            continue
        a, b = motion["start"], motion["end"]
        if a < start - 0.05 / fps or b <= a or b >= end:
            issues.append(record("motion.window", at, actual=[a, b], expected=[start, end]))
        if b > deadline + 0.05 / fps:
            issues.append(record("motion.late", at, actual=b, expected=deadline))
        if cfg["requireEase"]:
            if type(motion.get("eased")) is not bool:
                unknown.append(record("ease.missing", at))
            elif not motion["eased"]:
                issues.append(record("ease.linear", at))
        frames, visible = sample_row(row, panel, cfg, fps, at, result)
        valid.append((row["frame"][1], at, a, b, frames, visible))
    if not valid:
        return
    last_end = max(v[3] for v in valid)
    for row in rows:
        at = f"{pid}/{row['id']}"
        if "visibleUntil" in row:
            limit = row["visibleUntil"]
            if not number(limit):
                unknown.append(record("hold.missing", at))
            elif limit < end:
                end = limit
        if "holdOpacity" in row:
            value = row["holdOpacity"]
            if not number(value):
                unknown.append(record("hold.opacityMissing", at))
            elif value <= cfg["visibleOpacity"]:
                issues.append(record("hold.hidden", at, actual=value))
    hold = end - last_end
    trial = panel.get("readingSeconds")
    if trial is not None and (not number(trial) or trial < 0):
        raise ValueError("readingSeconds 需要非负实测秒数")
    target = max(cfg["minHold"], trial or 0)
    result["readingWindows"].append(dict(panel=pid, rows=len(valid), fullyVisible=round(last_end, 4),
                                         readableUntil=round(end, 4), seconds=round(hold, 4),
                                         minimum=target, trialSeconds=trial))
    if hold + 0.05 / fps < target:
        issues.append(record("hold.short", pid, actual=hold, expected=target))
    final_key = max(0, math.ceil((last_end - start) * fps - 0.05))
    for _, at, a, b, frames, visible in valid:
        if not frames:
            continue
        count = sum(0 <= k <= final_key for k in frames)
        if count < final_key + 1 or min(frames) < 0 or max(frames) >= (end - start) * fps - 0.05:
            unknown.append(record("samples.coverage", at, actual=count, expected=final_key + 1))
        else:
            result["stats"]["sampledRows"] += 1
            if visible is None:
                issues.append(record("visible.never", at))

    # Row order comes from the final positions, not AE's layer stack.
    valid.sort(key=lambda v: v[0], reverse=cfg["order"] == "bottomUp")
    for earlier, later in zip(valid, valid[1:]):
        if cfg["order"] == "free":
            break
        for i, key in ((2, "start"), (3, "finish"), (5, "visible")):
            x, y = earlier[i], later[i]
            if x is None or y is None:
                continue
            if y < x - 0.05 / fps:
                issues.append(record("order." + key, later[1], previous=earlier[1], times=[x, y]))
    for first, second in combinations(valid, 2):
        for k in first[4]:
            if k not in second[4]:
                continue
            a, b = first[4][k], second[4][k]
            if min(a[5], b[5]) <= cfg["visibleOpacity"]:
                continue
            result["stats"]["visiblePairs"] += 1
            dx = min(a[3], b[3]) - max(a[1], b[1])
            dy = min(a[4], b[4]) - max(a[2], b[2])
            if min(dx, dy) > cfg["tolerance"]:
                issues.append(record("rows.overlap", first[1], other=second[1],
                                     time=a[0], intersection=[dx, dy]))
                break


def audit(data):
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError("需要 version=1 清单")
    panels, rows = data.get("panels"), data.get("rows")
    if not isinstance(panels, list) or not panels or not isinstance(rows, list):
        raise ValueError("缺失卡片或行清单")
    policy = data.get("policy", {})
    if not isinstance(policy, dict) or not isinstance(policy.get("motion", {}), dict):
        raise ValueError("无效策略")
    cfg = dict(order="topDown", requireEase=True, visibleOpacity=5, minHold=0.5,
               tolerance=policy.get("tolerance", 1))
    for k, v in policy.get("motion", {}).items():
        if k not in cfg:
            raise ValueError(f"未知动效策略 {k}")
        cfg[k] = v
    if (cfg["order"] not in ("topDown", "bottomUp", "free")
            or type(cfg["requireEase"]) is not bool or not all(
                number(cfg[k]) and cfg[k] >= 0 for k in ("visibleOpacity", "minHold", "tolerance"))
            or cfg["visibleOpacity"] >= 100):
        raise ValueError("无效动效策略值")
    result = dict(settings=cfg, issues=[], unverified=[], readingWindows=[],
                  stats=dict(panels=len(panels), rows=len(rows), sampledRows=0,
                             samples=0, visiblePairs=0))
    for warning in data.get("warnings", []):
        result["unverified"].append(record("source.warning", "manifest", actual=str(warning)))
    groups = {p["id"]: {} for p in panels}
    if len(groups) != len(panels):
        raise ValueError("卡片 ID 重复")
    for r in rows:
        group = groups[r["panel"]]
        if r["id"] in group:
            raise ValueError("同卡行 ID 重复")
        group[r["id"]] = r
    for p in panels:
        check_panel(p, groups[p["id"]].values(), cfg, result)
    result["stats"].update(issues=len(result["issues"]), unverified=len(result["unverified"]))
    result["status"] = "issues" if result["issues"] else ("incomplete" if result["unverified"] else "pass")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    try:
        result = audit(json.loads(args.input.read_text(encoding="utf-8-sig")))
        js = json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2)
        if args.out:
            with args.out.open("x", encoding="utf-8") as f:
                f.write(js + "\n")
            print(result["status"], result["stats"])
        else:
            print(js)
        return {"pass": 0, "issues": 1, "incomplete": 2}[result["status"]]
    except (ValueError, OSError, TypeError, KeyError, OverflowError) as e:
        print(json.dumps(dict(status="invalid", error=str(e)), ensure_ascii=False))
        return 2


if __name__ == "__main__":
    sys.exit(main())
