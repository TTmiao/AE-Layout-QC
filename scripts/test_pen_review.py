"""Offline report behavior, including untrusted project labels and changed canvas sizes."""

import base64
import hashlib
from io import BytesIO
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from PIL import Image, PngImagePlugin

from pen_review import render_review


class ReviewPage(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="pen-review-")
        self.addCleanup(temp.cleanup)
        self.left = Path(temp.name) / "old.png"
        self.right = Path(temp.name) / "new.png"
        Image.new("RGBA", (2, 2), (255, 0, 0, 0)).save(self.left)
        info = PngImagePlugin.PngInfo()
        info.add_text("Description", "unpublished project note")
        image = Image.new("RGBA", (2, 2), (0, 255, 0, 0))
        image.putpixel((1, 1), (0, 0, 0, 255))
        image.save(self.right, pnginfo=info)
        self.rows = [dict(id="T1", name="副标题", kind="修改", fields="字号 48 → 50")]
        self.meta = dict(
            baseline="V01", revision="V02", title="试排", author="设计师", branch="字号调整",
            date="2026-01-01", status="待审核", note="留意断行", checks="重开通过",
        )

    def test_alpha_counts_visible_differences_and_drops_metadata(self):
        page = render_review(self.left, self.right, self.rows, self.meta)
        self.assertIn('data-mode="split"', page)
        self.assertIn("25.00%", page)
        self.assertIn("1 个像素", page)
        self.assertIn("字号 48 → 50", page)
        self.assertIn("修改 · 1", page)
        self.assertIn("留意断行", page)
        self.assertNotIn(str(self.left.parent), page)
        encoded = re.findall(r'src="data:image/png;base64,([^"]+)"', page)
        self.assertEqual(len(encoded), 2)
        with Image.open(BytesIO(base64.b64decode(encoded[-1]))) as rendered:
            self.assertEqual(rendered.getpixel((1, 1)), (0, 0, 0, 255))
            self.assertNotIn("Description", rendered.info)
        self.assertEqual(set(self.left.parent.iterdir()), {self.left, self.right})

    def test_one_version_or_mismatched_frames(self):
        page = render_review(None, self.right, [], {"revision": "V02"})
        self.assertIn('data-mode="after"', page)
        self.assertIn('data-view="before" hidden', page)
        self.assertEqual(page.count("<img "), 1)
        self.assertIn("没有记录到图层改动", page)
        Image.new("RGB", (3, 1)).save(self.left)
        page = render_review(self.left, self.right, [], self.meta)
        self.assertIn('data-view="split" hidden', page)
        self.assertIn('width="3" height="1"', page)
        self.assertIn('width="2" height="2"', page)
        self.assertIn("画布尺寸不同", page)
        self.assertNotIn("画面差异", page)

    def test_coverage_lists_gaps_and_reports_the_actual_working_version(self):
        meta = dict(self.meta, context=dict(current="V08", confirmed="V05", pending=2),
                    coverage=dict(checked="图层", missing="V01 未记录动效",
                                  unreadable="<img src=x>", manual="播放核对"))
        page = render_review(self.left, self.right, [], meta)
        self.assertIn("当前 V08 · 确认 V05 · 待审 2", page)
        self.assertIn("请核对未覆盖项", page)
        self.assertIn("V01 未记录动效", page)
        self.assertIn("采集异常", page)
        self.assertNotIn("<img src=x>", page)
        self.assertIn("仅供查阅", page)
        self.assertNotIn("提交审核决定", page)

    def test_labels_are_text_only_and_cannot_rewrite_script(self):
        unsafe = '"</script><script>bad()</script><img src=x>$right'
        page = render_review(
            self.left, self.right, [dict.fromkeys(self.rows[0], unsafe)],
            dict.fromkeys(self.meta, unsafe),
        )
        self.assertEqual(page.count("<script>"), 1)
        self.assertEqual(page.count("<img "), 2)
        self.assertNotIn(unsafe, page)
        self.assertIn("&quot;&lt;/script&gt;", page)
        self.assertIn("$right", page)
        self.assertNotIn("innerHTML", page)
        script = page.split("<script>")[1].split("</script>")[0]
        expected = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        self.assertIn(f"script-src 'sha256-{expected}'", page)
        self.assertIn("default-src 'none'", page)


if __name__ == "__main__":
    unittest.main()
