"""Run the applicable audits. Read-only except for an optional, new report."""
import argparse
import json
from pathlib import Path
import sys

import audit_layout
import check_motion


def run(data, pngdir=None, still=False):
    def perform(fn):
        try:
            return fn()
        except (ImportError, ValueError, KeyError, OSError, TypeError, IndexError,
                OverflowError, ArithmeticError, AttributeError) as exc:
            return {"status": "invalid", "error": str(exc)}

    def pixels():
        if pngdir is None:
            return {"status": "incomplete", "unverified": [{"code": "missing.pngdir"}]}
        import check_pixels
        root = pngdir.resolve(strict=True)
        return check_pixels.audit(data, lambda panel: check_pixels.load_panel(root, panel))

    reports = {"layout": perform(lambda: audit_layout.audit(data)), "pixels": perform(pixels)}
    if not still:
        reports["motion"] = perform(lambda: check_motion.audit(data))
    statuses = {r["status"] for r in reports.values()}
    status = next(s for s in ("invalid", "issues", "incomplete", "pass") if s in statuses)
    return dict(status=status, scope="still" if still else "animated", reports=reports,
                requiresVisualReview=["composite readability", "content and assets",
                                      "mask contours and corners", "master and seams"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("--png-dir", type=Path)
    p.add_argument("--still", action="store_true", help="For static deliverables only")
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    try:
        data = json.loads(args.input.read_text(encoding="utf-8-sig"))
        r = run(data, args.png_dir, args.still)
        if args.out:
            output = json.dumps(r, ensure_ascii=False, allow_nan=False, indent=2)
            with args.out.open("x", encoding="utf-8") as f:
                f.write(output + "\n")
        else:
            print(json.dumps(r, ensure_ascii=False, allow_nan=False))
        for section, item in r["reports"].items():
            print(section, item["status"], item.get("stats", item.get("error", "")), file=sys.stderr)
        return {"pass": 0, "issues": 1, "invalid": 2, "incomplete": 2}[r["status"]]
    except (ValueError, OSError, TypeError, OverflowError) as exc:
        print("invalid", str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())