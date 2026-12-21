"""Contract and failure checks. Use render.py --smoke for the browser path."""

import json
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from browser import CanvasCDP
from quality import reject_lime
from render import HERE, analyze, render, seek_check


class Frames:
    def frame(self, number, fps=60):
        return str(number * 60 // fps).encode()


class DeckTests(unittest.TestCase):
    def test_seek_contract(self):
        deck = {"total": 30, "scenes": [{"start": 15, "cut": 6}]}
        self.assertEqual(list(seek_check(Frames(), deck)), [29, 18, 0])

        class Broken:
            def frame(self, number, fps=60):
                return bytes([number])

        with self.assertRaisesRegex(ValueError, "Seek mismatch"):
            seek_check(Broken(), deck)
        for index, rate in [(-1, 60), (1.25, 60), (3, 0)]:
            with self.assertRaises(ValueError):
                CanvasCDP(None).frame(index, rate)

    def test_no_external_analyzer(self):
        with patch.dict("os.environ", {}, clear=True), patch("subprocess.run") as run:
            self.assertEqual(analyze(Path("test.mp4"), False), "disabled")
            self.assertEqual(analyze(Path("test.mp4"), True), "unavailable")
            run.assert_not_called()

    def test_explicit_hook(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            tool = root / "scripts/video_analyzer.py"
            tool.parent.mkdir()
            tool.touch()
            with (
                patch.dict(
                    "os.environ", {"REELCUE_HOME": d, "REELCUE_PYTHON": str(tool)}
                ),
                patch("subprocess.run") as run,
            ):
                self.assertEqual(analyze(root / "deck.mp4", True), "analyzed")
                run.assert_called_once_with(
                    [tool, tool, root / "deck.mp4", root / "video.json"], check=True
                )

    def test_bad_frames(self):
        with self.assertRaisesRegex(ValueError, "Blank"):
            reject_lime(bytes(600), 1)
        with self.assertRaisesRegex(ValueError, "yellow-green"):
            reject_lime(bytes([195, 245, 13]), 2)

    def test_inject_backend(self):
        @contextmanager
        def custom(html):
            self.assertTrue(html.exists())
            yield Frames()

        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            with (
                patch("render.chrome", side_effect=AssertionError),
                self.assertRaisesRegex(ValueError, "PNG"),
            ):
                render(
                    HERE / "examples/monograph.json", out, silent=True, backend=custom
                )
            self.assertFalse((out / "score.wav").exists())
            self.assertFalse((out / "deck.mp4").exists())
            self.assertEqual(
                json.loads((out / "timeline.json").read_text())["total"], 1200
            )


if __name__ == "__main__":
    unittest.main()
