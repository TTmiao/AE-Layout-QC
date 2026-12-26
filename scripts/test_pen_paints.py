"""In-memory checks for isolated Pen paints; never invokes a desktop application."""
import hashlib
import io
from pathlib import Path
import unittest
from unittest.mock import patch

from PIL import Image

from pen_paints import render


def gradient(kind="linear", colors=("#FF0000", "#00FF00", "#0000FF"), **options):
    return dict(type="gradient", gradientType=kind,
                colors=[dict(position=i/(len(colors)-1), color=color)
                        for i, color in enumerate(colors)], **options)


def raster(kind="rectangle", width=60, height=40, root=None, assets=None, **props):
    node = dict(id="shape", type=kind, bounds=dict(x=0, y=0, width=width, height=height), **props)
    with Image.open(io.BytesIO(render(node, root, assets or {}))) as result:
        return result.convert("RGBA")


class LocalPaints(unittest.TestCase):
    def test_multistop_rotation_and_center(self):
        im = raster(fill=gradient(rotation=180))
        self.assertEqual(im.size, (120, 80))
        self.assertGreater(im.getpixel((40, 0))[0], 248)
        self.assertGreater(im.getpixel((40, 39))[1], 248)
        self.assertGreater(im.getpixel((40, 79))[2], 248)
        im = raster(fill=gradient(rotation=90, center={"x": .25}, size={"height": .3}))
        self.assertEqual(im.getpixel((0, 10)), (0, 0, 255, 255))
        self.assertEqual(im.getpixel((119, 10)), (255, 0, 0, 255))

    def test_transparent_stop_and_fill_opacity(self):
        im = raster(fill=gradient(colors=("#ff0000", "#0000ff00"), opacity=.5))
        red, green, blue, alpha = im.getpixel((20, 40))
        self.assertEqual((red, green, blue), (255, 0, 0))
        self.assertLessEqual(abs(alpha-64), 2)

    def test_radial_angular_and_stack(self):
        im = raster(fill=gradient("radial", size={"width": .5, "height": 1}))
        self.assertGreater(im.getpixel((60, 40))[0], 240)
        self.assertEqual(im.getpixel((10, 40)), (0, 0, 255, 255))
        im = raster(fill=gradient("angular"))
        self.assertGreater(im.getpixel((60, 3))[0], 245)
        self.assertGreater(im.getpixel((60, 77))[1], 245)
        self.assertGreater(im.getpixel((59, 3))[2], 245)
        im = raster(fill=["#F00", dict(type="color", color="#0F0", enabled=False), "#0000FF80"])
        self.assertEqual(im.getpixel((12, 20)), (127, 0, 128, 255))
        im = raster(fill=["#F00", dict(type="color", color="#00F", opacity=.5)])
        self.assertEqual(im.getpixel((12, 20)), (127, 0, 128, 255))

    def test_gradient_and_inner_shadow_are_both_retained(self):
        fill = gradient(rotation=30)
        plain = raster(fill=fill)
        shaded = raster(fill=fill, effect=[dict(type="shadow", shadowType="inner",
                        color="#000", offset=dict(x=6), blur=1, spread=1)])
        self.assertEqual(shaded.getpixel((2, 40)), (0, 0, 0, 255))
        self.assertEqual(plain.getpixel((60, 40)), shaded.getpixel((60, 40)))
        self.assertNotEqual(plain.getpixel((2, 40)), shaded.getpixel((2, 40)))
        wide = raster(fill="#fff", effect=dict(type="shadow", shadowType="inner", spread=12))
        self.assertEqual(wide.getpixel((23, 40)), (0, 0, 0, 255))
        self.assertEqual(wide.getpixel((24, 40)), (255, 255, 255, 255))

    def test_separate_corners_and_dashes(self):
        im = raster(fill="#fff", cornerRadius=[8, 0, 9, 0])
        self.assertEqual([im.getpixel(pt)[3] for pt in [(0,0), (119,0), (119,79), (0,79)]],
                         [0, 255, 0, 255])
        im = raster(stroke="#fff", strokeWidth=2, strokeDashPattern=[4, 4])
        self.assertGreater(im.getpixel((4, 1))[3], 0)
        self.assertEqual(im.getpixel((12, 1))[3], 0)
        im = raster(stroke="#F00", strokeWidth=dict(left=4, right=3, top=2, bottom=5))
        self.assertEqual(im.getpixel((60, 40))[3], 0)
        self.assertEqual(im.getpixel((60, 75))[0], 255)

    def test_vector_path_and_hole(self):
        d = "M0,0 L60,0 L60,40 L0,40 Z M12,10 L48,10 L48,30 L12,30 Z"
        im = raster("path", geometry=d, viewBox=[0, 0, 60, 40], fill=gradient(), fillRule="evenodd")
        self.assertEqual(im.getpixel((0, 0))[3], 255)
        self.assertEqual(im.getpixel((60, 40))[3], 0)
        im = raster("path", geometry=d, viewBox=[0, 0, 60, 40], fill=gradient())
        self.assertEqual(im.getpixel((60, 40))[3], 255)
        im = raster("path", geometry="M0 0 C10 30 40 10 60 40 L0 40 Z",
                    viewBox=[0, 0, 60, 40], fill=gradient())
        self.assertEqual(im.getpixel((10, 70))[3], 255)
        self.assertEqual(im.getpixel((110, 10))[3], 0)
        line = raster("path", geometry="M10 16 H48", viewBox=[0, 0, 60, 40],
                      stroke=gradient(), strokeWidth=4, strokeAlignment="center")
        self.assertEqual(line.getpixel((40, 30))[3], 255)
        self.assertEqual(line.getpixel((40, 34))[3], 255)

    def test_ring_arc_and_polygon(self):
        im = raster("ellipse", innerRadius=.6, fill="#fff")
        self.assertEqual(im.getpixel((60, 40))[3], 0)
        self.assertEqual(im.getpixel((60, 8))[3], 255)
        im = raster("ellipse", sweepAngle=90, fill="#fff")
        self.assertEqual(im.getpixel((90, 25))[3], 255)
        self.assertEqual(im.getpixel((90, 55))[3], 0)
        im = raster("polygon", polygonCount=5, fill="#fff")
        self.assertEqual(im.getpixel((60, 40))[3], 255)
        self.assertEqual(im.getpixel((4, 4))[3], 0)

    def test_image_digest_and_safe_path(self):
        buf = io.BytesIO()
        Image.new("RGB", (8, 8), "red").save(buf, "PNG")
        payload = buf.getvalue()
        fill = dict(type="image", url="tile.png", mode="contain")
        root = Path(__file__).resolve().parent
        with patch("pen_paints.safe") as local:
            local.return_value.stat.return_value.st_size = len(payload)
            local.return_value.read_bytes.return_value = payload
            with self.assertRaisesRegex(ValueError, "图片已改变"):
                raster(fill=fill, root=root, assets={"tile.png": "0"*64})
            im = raster(fill=fill, root=root, assets={"tile.png": hashlib.sha256(payload).hexdigest()})
            self.assertEqual(im.getpixel((12, 10))[3], 0)
            self.assertEqual(im.getpixel((60, 40)), (255, 0, 0, 255))
            with self.assertRaises(ValueError):
                raster(fill=dict(fill, url="../outside.png"), root=root)
            with self.assertRaises(ValueError):
                raster(fill=dict(fill, url="https://example.invalid/image.png"), root=root)
            self.assertEqual(local.call_count, 2)

    def test_image_affine_crop_before_fit(self):
        source = Image.new("RGBA", (20, 20), "red")
        source.paste("blue", (10, 0, 20, 20))
        buf = io.BytesIO()
        source.save(buf, "PNG")
        data = buf.getvalue()
        with patch("pen_paints.safe") as local:
            local.return_value.stat.return_value.st_size = len(data)
            local.return_value.read_bytes.return_value = data
            def crop(transform):
                return raster(width=20, height=20, root=Path(__file__).resolve().parent,
                              fill=dict(type="image", mode="contain", url="a.png", transform=transform),
                              assets={"a.png": hashlib.sha256(data).hexdigest()})
            self.assertEqual(crop(None).tobytes(), crop([1,0,0,1,0,0]).tobytes())
            right = crop([2,0,0,1,-1,0])
            self.assertEqual(right.getpixel((3,12))[3], 0)
            self.assertEqual(right.getpixel((12,12)), (0,0,255,255))
            zoom = crop([2.5,0,0,2.5,-.75,-.75])
            self.assertEqual(zoom.getpixel((1,4)), (255,0,0,255))
            self.assertEqual(zoom.getpixel((38,4)), (0,0,255,255))
            flipped = crop([-1,0,0,1,1,0])
            self.assertEqual(flipped.getpixel((2,12)), (0,0,255,255))
            for bad in ([0]*6, [1,2], [1,0,0,"x",0,0], [.0001,0,0,.0001,0,0]):
                with self.assertRaises(ValueError):
                    crop(bad)

    def test_center_stroke_in_matching_clipped_parent_only(self):
        node = dict(type="rectangle", id="rect", parent="clip", bounds=dict(width=32,height=24),
                    strokeAlignment="center", strokeWidth=1, stroke="#fff", fill=gradient())
        with self.assertRaises(ValueError):
            render(node, None, {})
        payload = render(node, None, {}, clipped=True)
        with Image.open(io.BytesIO(payload)) as im:
            self.assertEqual(im.getpixel((0, 10)), (255,255,255,255))
            self.assertNotEqual(im.getpixel((1, 10)), (255,255,255,255))

    def test_reject_oversize_unknown_or_unsafe(self):
        for props in [dict(width=8000, height=8000), dict(fill=gradient("mesh")),
                      dict(fill=gradient(transform=[[1, 0], [0, 1]])),
                      dict(fill=gradient(blendMode="multiply")), dict(stroke="#fff", strokeDash=[0,2]),
                      dict(stroke="#fff", strokeAlignment="outer"), dict(kind="text", content="text")]:
            with self.subTest(props=props), self.assertRaises(ValueError):
                raster(**props)
