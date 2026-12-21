"""Offline proof, copy, editable-layer and print regression tests."""

import json
import tempfile
import unittest
from pathlib import Path

import pymupdf
from PIL import ImageChops

from build import build, compose, example
from canvas import HERE, MASTERS, configure, save
from preflight import (
    check_rgb,
    copy_policy_lint,
    cover_copy_lint,
    load_policy,
)
from proofs import render

NAMES = list(MASTERS)


class CoverTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        configure()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)

    def test_all_masters(self):
        for name in NAMES:
            with self.subTest(name=name):
                doc = compose(example(name))
                path = self.out / (name + ".op")
                save(path, doc)
                self.assertEqual(
                    path.read_bytes(), (HERE / "masters" / path.name).read_bytes()
                )
                (board,) = doc["children"]
                self.assertFalse(any(n["id"] == "watermark" for n in board["children"]))
                if name in NAMES[:4]:
                    png = render(board)
                    self.assertEqual(list(png.size), MASTERS[name]["size"])
                    self.assertIsNotNone(png.getbbox())
                    self.assertEqual(
                        png.tobytes(),
                        render(json.loads(path.read_bytes())["children"][0]).tobytes(),
                    )

    def test_social_signature(self):
        for name in NAMES[:4]:
            doc = compose(example(name), "custom", "Demo Studio")
            (board,) = doc["children"]
            self.assertEqual(
                [n["content"] for n in board["children"] if n["id"] == "watermark"],
                ["Demo Studio"],
            )
            self.assertIsNotNone(
                ImageChops.difference(
                    render(board), render(compose(example(name))["children"][0])
                ).getbbox()
            )

    def test_clients_reject_signature_even_with_policy_disabled(self):
        for name in NAMES[4:]:
            brief = example(name)
            for mode, text in (
                ("none", "Demo"),
                ("custom", "Demo"),
                ("custom", ""),
                ("other", ""),
            ):
                with self.assertRaisesRegex(ValueError, "Client"):
                    compose(brief, mode, text)
            with self.assertRaises(ValueError):
                compose(brief | {"signature": "Demo"})
            doc = compose(brief)
            doc["children"][0]["children"][0]["id"] = "watermark"
            with self.assertRaisesRegex(ValueError, "signature"):
                cover_copy_lint(MASTERS[name], brief, doc, "", {})

    def test_policy(self):
        rules = load_policy()
        self.assertEqual(len(rules), 5)
        for phrase in ["Ｇuaranteed ReSulTs", "T Ｂ D", "{{name}}"]:
            with self.assertRaises(ValueError):
                copy_policy_lint({"children": [phrase]}, rules)
        path = self.out / "policy.json"
        for category in rules:
            save(path, {category: ["Test phrase"]})
            with self.assertRaisesRegex(ValueError, category):
                copy_policy_lint("Ｔｅｓｔ phrase", load_policy(path))
            save(path, {category: []})
            copy_policy_lint("Test phrase", load_policy(path))
        for malformed in [{"typo": []}, {"claims": "example"}, {"claims": [" "]}]:
            save(path, malformed)
            with self.assertRaises(ValueError):
                load_policy(path)
        brief = example(NAMES[1]) | {"headline": "TBD"}
        with self.assertRaisesRegex(ValueError, "placeholders"):
            compose(brief)
        save(path, {"placeholders": []})
        compose(brief, policy=path)
        with self.assertRaisesRegex(ValueError, "claims"):
            compose(brief | {"headline": "保证见效"}, policy=path)

    def test_edit_stays_in_text_box(self):
        brief = example(NAMES[3])
        (board,) = compose(brief)["children"]
        text = next(n for n in board["children"] if n["id"] == "change")
        after = render(board)
        text["content"] = brief["before"]
        delta = ImageChops.difference(after, render(board)).getbbox()
        self.assertIsNotNone(delta)
        x, y, r, b = delta
        self.assertTrue(text["x"] <= x < r <= text["x"] + text["width"])
        self.assertTrue(text["y"] <= y < b <= text["y"] + text["height"])

    def test_pdf_round_trip(self):
        for name in NAMES[4:]:
            with self.subTest(name=name):
                report = build(example(name), self.out)
                path = self.out / (name + ".pdf")
                content = path.read_bytes()
                self.assertEqual(
                    (
                        report["missingGlyphs"],
                        report["markCount"],
                        report["acidLimePixels"],
                    ),
                    (0, 0, 0),
                )
                self.assertGreater(report["nonspaceCharacters"], 300)
                self.assertLess(report["proofMeanAbsError"], 6)
                with pymupdf.open(path) as pdf:
                    self.assertEqual(len(pdf), 1)
                    self.assertFalse(pdf[0].get_images())
                    self.assertEqual(len(pdf[0].get_fonts()), 4)
                    self.assertIn(example(name)["headline"], pdf[0].get_text())
                build(example(name), self.out)
                self.assertEqual(content, path.read_bytes())

    def test_invalid_layout_and_data(self):
        for index, change in [
            (0, {"headline": "\ufffd"}),
            (2, {"fixed": 901}),
            (4, {"disclosure": "draft"}),
            (5, {"name": "Long company name" * 8}),
        ]:
            with self.assertRaises(ValueError):
                compose(example(NAMES[index]) | change)
        with self.assertRaises(ValueError):
            check_rgb((180, 245, 15))


if __name__ == "__main__":
    unittest.main()
