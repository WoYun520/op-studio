"""Silent stage, manifest and overlay checks. No music installation needed."""

import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

from capture import open_stage
from check_watermark import check_frame
from film import produce
from project import FORMATS, SAMPLE, build, compile_edit
from verify import verify


class SilentTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)
        self.data = json.loads(SAMPLE.read_bytes())
        self.path = self.out / "example.json"

    def write(self):
        self.path.write_text(json.dumps(self.data))

    def test_silent_clock(self):
        with (
            patch.dict("os.environ", {}, clear=True),
            patch("subprocess.run") as command,
        ):
            produce(SAMPLE, self.out)
            command.assert_not_called()
        for aspect, (width, height, count) in FORMATS.items():
            folder = self.out / aspect
            plan = json.loads((folder / "timeline.json").read_bytes())
            self.assertEqual(
                (plan["width"], plan["height"], plan["frames"]), (width, height, count)
            )
            self.assertEqual(plan["watermark"], "none")
            self.assertEqual(plan["fps"], 60)
            self.assertEqual(sum(s["frames"] for s in plan["scenes"]), count)
            self.assertEqual(
                {p.name for p in folder.iterdir()}, {"timeline.json", "film.html"}
            )
            self.assertNotIn("data:image", (folder / "film.html").read_text())
        with self.assertRaises(ValueError):
            produce(SAMPLE, self.out)

    def test_browser_seek_and_visible_paper(self):
        for aspect, (w, h, count) in FORMATS.items():
            folder = self.out / aspect
            build(SAMPLE, aspect, folder)
            with open_stage(folder / "film.html") as capture:
                end = capture(count - 1)
                first = capture(0)
                self.assertNotEqual(first, end)
                self.assertEqual(end, capture(count - 1))
                for frame in (first, end):
                    with Image.open(BytesIO(frame)) as image:
                        self.assertEqual(image.size, (w, h))
                        check_frame(image.convert("RGB").tobytes(), w, h)

    def test_no_signature_config(self):
        for key in ("watermark", "signature", "byline"):
            self.path.write_text(json.dumps(self.data | {key: "Test Studio"}))
            with self.assertRaises(ValueError):
                compile_edit(self.path, "16x9")
        self.data["scenes"][0]["watermark"] = "Test Studio"
        self.write()
        with self.assertRaises(ValueError):
            compile_edit(self.path, "9x16")

    def test_bad_timing(self):
        for value in ([300, 0], [301, 150], [False, 150], [2.5, 160], [-1, 160]):
            self.data["scenes"][0]["frames"] = value
            self.write()
            with self.assertRaises(ValueError):
                compile_edit(self.path, "16x9")

    def test_json_is_data_only(self):
        self.data["product"] = "</script><script>"
        self.write()
        build(self.path, "9x16", self.out / "custom")
        html = (self.out / "custom/film.html").read_text()
        self.assertEqual(html.count("</script>"), 1)
        self.assertNotIn(self.data["product"], html)

    def test_screen_allowlist(self):
        for name in ("screen.png", "portrait.png"):
            Image.new("RGB", (64, 32), "navy").save(self.out / name)
        scene = self.data["scenes"][0]
        scene.update(view="screen", png={"16x9": "screen.png", "9x16": "portrait.png"})
        self.write()
        plan, images = compile_edit(self.path, "9x16")
        self.assertTrue(
            images[plan["scenes"][0]["image"]].startswith("data:image/png;base64,")
        )
        with tempfile.TemporaryDirectory() as outside:
            foreign = Path(outside) / "outside.png"
            foreign.write_bytes((self.out / "screen.png").read_bytes())
            scene["png"]["16x9"] = str(foreign)
            self.write()
            with self.assertRaises(ValueError):
                compile_edit(self.path, "16x9")

    def test_overlay_or_lime(self):
        frame = np.empty((100, 200, 3), dtype=np.uint8)
        frame[:] = [248, 246, 240]
        frame[40:65, 75:100] = [7, 39, 80]
        check_frame(frame.tobytes(), 200, 100)
        for y, x, value in [
            (2, 179, [30, 40, 50]),
            (81, 199, [20, 60, 90]),
            (50, 80, [201, 240, 7]),
        ]:
            invalid = frame.copy()
            invalid[y, x] = value
            with self.assertRaises(ValueError):
                check_frame(invalid.tobytes(), 200, 100)

    def test_timing_mismatch_blocks_release(self):
        first = {"packets": 1980, "streamSha256": "same", "packetTableSha256": "first"}
        with (
            patch("verify.inspect", return_value={}),
            patch(
                "verify.lock",
                side_effect=[first, first | {"packetTableSha256": "second"}],
            ),
            self.assertRaisesRegex(ValueError, "timing"),
        ):
            verify("candidate", "16x9", "picture")


if __name__ == "__main__":
    unittest.main()
