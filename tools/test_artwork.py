"""Regression tests for the public, bilingual README artwork."""
import re
import struct
import unittest
from xml.etree import ElementTree as ET

import build_artwork as art


class ArtworkTests(unittest.TestCase):
    def test_checked_in_vectors(self):
        for name, build in (("cover", art.cover), ("pen-bridge", art.bridge)):
            with self.subTest(name=name):
                data = (art.ASSETS / (name+".svg")).read_bytes()
                self.assertEqual(data, build().encode("utf-8"))
                svg = data.decode("utf-8")
                art.verify(svg)
                # Share the same vector masters across locales and platforms.
                self.assertNotRegex(svg, r"<(?:image|text|script)\b|(?:href|src)=")
                ids = re.findall(r'\bid="([^"]+)"', svg)
                self.assertEqual(len(set(ids)), len(ids))
                for ref in re.findall(r"url\(([^)]+)\)", svg):
                    self.assertIn(ref, {"#"+ident for ident in ids})

    def test_png_fallbacks(self):
        for stem, height in (("cover", 1200), ("pen-bridge", 1350)):
            with self.subTest(stem=stem):
                data = (art.ASSETS / (stem+".png")).read_bytes()
                self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual(struct.unpack(">IIBB", data[16:26]), (2880, height, 8, 6))
                offset, chunks = 8, []
                while offset < len(data):
                    length, kind = struct.unpack_from(">I4s", data, offset)
                    chunks.append(kind)
                    offset += length+12
                self.assertEqual(offset, len(data))
                self.assertEqual(set(chunks), {b"IHDR", b"IDAT", b"IEND"})

    def test_a_rotated_or_offset_plane_fails(self):
        for token, value in ((1, ".002"), (2, "-1.124"), (4, "1129"), (5, "237")):
            with self.subTest(matrix_component=token):
                tree = ET.fromstring(art.cover())
                layer = tree.find("./*[@id='cover-dimensions']")
                p = layer.get("transform")[7:-1].split()
                p[token] = value
                layer.set("transform", "matrix("+" ".join(p)+")")
                with self.assertRaises(ValueError):
                    art.verify(ET.tostring(tree))

    def test_local_misalignments_fail(self):
        for build, part, attr in ((art.cover, "title", "width"),
                                  (art.cover, "row", "x"),
                                  (art.bridge, "subhead", "y"),
                                  (art.bridge, "rail", "height")):
            with self.subTest(part=part, attr=attr):
                tree = ET.fromstring(build())
                element = tree.findall(f".//*[@data-part='{part}']")[1]
                element.set(attr, str(float(element.get(attr)) + 0.01))
                with self.assertRaises(ValueError):
                    art.verify(ET.tostring(tree))


if __name__ == "__main__":
    unittest.main()
