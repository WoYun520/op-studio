"""Portable plane checks and a real, optional Apple Vision round trip."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from base64 import b64decode
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageChops, ImageDraw, ImageFont

from composition import FILES, PREVIEW, compose, label
from planes import INK, backdrop, cutout, depth, luminance, safe_zone
from preview import tools
from sample import still_life
from split import HERE, has_vision, sha


class Planes(unittest.TestCase):
    def setUp(self):
        self.size = (480, 320)
        self.image = Image.new("RGB", self.size, "black")
        self.mask = Image.new("L", self.size, 0)
        ImageDraw.Draw(self.mask).rectangle((300, 50, 440, 230), fill=255, outline=180)
        ImageDraw.Draw(self.image).rectangle((300, 50, 440, 230), fill="red")

    def test_no_fake_foreground(self):
        for level in (0, 255):
            with self.assertRaisesRegex(ValueError, "foreground"):
                cutout(self.image, Image.new("L", self.size, level))
        with self.assertRaisesRegex(ValueError, "aligned"):
            cutout(self.image, Image.new("L", (1, 1)))
        with self.assertRaises(ValueError):
            safe_zone(Image.new("L", self.size, 255))

    def test_mask_and_contrast(self):
        subject, bbox, stats = cutout(self.image, self.mask)
        self.assertEqual(bbox, [300, 50, 141, 181])
        self.assertGreater(stats["partial"], 0)
        alpha = subject.getchannel("A")
        bg = backdrop(self.image, alpha)
        self.assertIsNone(bg.getbbox())
        zone = safe_zone(alpha)
        veil, ratio = depth(bg, subject, zone)
        self.assertEqual(veil.mode, "RGBA")
        self.assertGreaterEqual(ratio["minimum"], 4.5)
        self.assertEqual(veil.getchannel("A").getextrema()[0], 0)
        with self.assertRaisesRegex(ValueError, "intersects"):
            depth(bg, subject, bbox)
        with self.assertRaisesRegex(ValueError, "outside"):
            depth(bg, subject, [-1, 0, 44, 32])

    def test_tiny_edge_and_hidden_pixels(self):
        self.mask.putpixel((45, 22), 1)
        self.image.putpixel((45, 22), (255, 22, 66))
        subject, _, stats = cutout(self.image, self.mask)
        self.assertEqual(subject.getpixel((45, 22)), (0, 0, 0, 0))
        self.assertEqual(
            sum(stats[k] for k in ("transparent", "opaque", "partial")), stats["pixels"]
        )

    def test_exact_registered_composite(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            info = compose(self.image, self.mask, "Ink", folder)
            self.check_output(folder, info, self.size)

    def check_output(self, folder, info, size):
        self.assertEqual(len(info["layers"]), 4)
        x, y, w, h = info["safeTextZone"]
        bounds = (x, y, x + w, y + h)
        merged = Image.new("RGBA", size)
        for i, name in enumerate(info["layers"]):
            with Image.open(folder / name) as plane:
                self.assertEqual(plane.size, size)
                self.assertEqual(plane.mode, "RGBA")
                if i == 2:
                    a, b, c, d = plane.getbbox()
                    self.assertTrue(x <= a < c <= x + w and y <= b < d <= y + h)
                    base = luminance(merged.crop(bounds).convert("RGB"))
                    ink = luminance(Image.new("RGB", (1, 1), INK))[0, 0]
                    contrast = float((base.min() + 0.05) / (ink + 0.05))
                    self.assertGreaterEqual(contrast, 4.5)
                    self.assertAlmostEqual(
                        contrast, info["contrast"]["minimum"], places=3
                    )
                if i == 3:
                    alpha = plane.getchannel("A")
                    self.assertIsNone(alpha.crop(bounds).getbbox())
                    self.assertEqual(alpha.getextrema(), (0, 255))
                merged.alpha_composite(plane)
        with Image.open(folder / PREVIEW) as preview:
            self.assertIsNone(
                ImageChops.difference(
                    merged.convert("RGB"), preview.convert("RGB")
                ).getbbox()
            )
        doc = json.loads((folder / "layers.op").read_bytes())
        nodes = doc["children"][0]["children"]
        self.assertEqual(
            [n["type"] for n in nodes], ["rectangle", "text", "rectangle", "rectangle"]
        )
        self.assertEqual(nodes[1]["content"], info["typography"]["title"])
        self.assertEqual(
            [nodes[1][k] for k in ("x", "y", "width", "height")], [x, y, w, h]
        )
        for i in (0, 2, 3):
            self.assertEqual(
                b64decode(nodes[i]["fill"][0]["url"].split(",")[1]),
                (folder / FILES[3 - i]).read_bytes(),
            )

    def test_font_errors_and_size_limit(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, {"VISION_FONT": str(Path(tmp) / "missing.ttf")}),
            self.assertRaisesRegex(ValueError, "font"),
        ):
            label(self.size, [10, 10, 220, 64], "Ink", None)
        with self.assertRaisesRegex(ValueError, "too long"):
            label(self.size, [0, 0, 100, 40], "Title" * 100, None)

    def test_portable_fallback(self):
        with patch(
            "composition.font_for", return_value=ImageFont.load_default(size=100)
        ):
            plane, node = label(self.size, [40, 40, 240, 140], "Ink", None)
            self.assertIsNotNone(plane.getbbox())
            self.assertGreaterEqual(node["fontSize"], 16)

    def test_path_priority(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, {"OP_BIN": str(Path(tmp) / "missing")}),
        ):
            exe = Path(sys.executable).resolve()
            self.assertEqual(tools("op", exe, exe), (exe, exe))
            with self.assertRaisesRegex(ValueError, "OP_BIN"):
                tools("op")
            self.assertIsNone(tools("pillow"))

    def test_native_platform_guard(self):
        with patch("split.sys.platform", "linux"):
            self.assertFalse(has_vision())
        with (
            patch("split.sys.platform", "darwin"),
            patch("split.platform.mac_ver", return_value=("13.6", (), "")),
        ):
            self.assertFalse(has_vision())

    @unittest.skipUnless(
        has_vision(), "Native foreground extraction requires macOS 14+ and Apple Vision"
    )
    def test_native_split(self):
        with tempfile.TemporaryDirectory(prefix="Vision test ") as tmp:
            dest = Path(tmp)
            source = dest / "mug.png"
            still_life().save(source)
            cmd = [
                sys.executable,
                "-B",
                HERE / "split.py",
                source,
                "--title",
                "Form",
                "--out",
                dest,
            ]
            subprocess.run(cmd, check=True, timeout=240)
            folder = dest / "mug"
            info = json.loads((folder / "layers.json").read_bytes())
            self.assertEqual(info["sourceSha256"], sha(source))
            self.assertGreaterEqual(info["instances"], 1)
            self.assertGreater(info["alpha"]["partial"], 0)
            self.assertLess(info["bbox"][0], 805)
            self.assertGreater(info["bbox"][0] + info["bbox"][2], 805)
            for name, digest in info["files"].items():
                self.assertEqual(sha(folder / name), digest)
            self.check_output(folder, info, (1280, 900))
            if tools("auto"):
                self.assertEqual(info["renderer"], "op export")
                with Image.open(folder / "op-preview.png") as rendered:
                    self.assertEqual(rendered.size, (1280, 900))
                    self.assertGreater(rendered.getpixel((805, 500))[0], 160)
            duplicate = subprocess.run(
                cmd, capture_output=True, check=False, timeout=15
            )
            self.assertNotEqual(duplicate.returncode, 0)
            self.assertIn(b"fresh output", duplicate.stderr)


if __name__ == "__main__":
    unittest.main()
