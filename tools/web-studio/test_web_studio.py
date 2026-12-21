"""Local gates for the factory, including negative controls for browser measurements."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from blind_judge import publish, worksheet
from bundle import HERE, build, digest, export, inventory, read_brief, validate
from chrome import DESKTOP, launch, settle, viewport
from web_audit import FILLER, INSPECT, glyphs, money


class StudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.base = Path(cls.temp.name)
        cls.source = cls.base / "site-brief.json"
        data = read_brief(HERE / "site-brief.json")
        data["brand"] = "Type & <Studio>"
        data["inbox"] = "studio@example.test"
        cls.source.write_text(json.dumps(data))
        cls.out = cls.base / "release"
        cls.bundle = build(cls.source, cls.out)

    def test_autoescaped_offer_and_no_private_paths(self):
        html = (self.bundle / "index.html").read_text()
        self.assertIn("Type &amp; &lt;Studio&gt;", html)
        self.assertNotIn(str(self.base), html)
        self.assertFalse(FILLER.search(html))
        self.assertNotIn("https://", html)
        self.assertIn('data-inbox="studio@example.test"', html)
        self.assertFalse((self.bundle / "site-brief.json").exists())

    def test_inconsistent_briefs_rejected(self):
        for dotted, bad in [
            ("template", "unsupported"),
            ("slug", "../release"),
            ("pricing.discount", 100),
            ("pricing.discount", True),
            ("pricing.plans.0.monthly", -20),
            ("pricing.plans.1.monthly", 2.1),
            ("pricing.features", ["Seats"]),
            ("workflows.2.selection", [50, 50, 85, 92]),
            ("workflows.1.selection", [30, 30, 0, 30]),
            ("inbox", "team@example.test?cc=invalid"),
            ("compare.variants", []),
            ("questions", []),
            ("sources", []),
            ("heading", ["One line"]),
        ]:
            with self.subTest(key=dotted):
                data = read_brief(self.source)
                obj = data
                *keys, field = dotted.split(".")
                for key in keys:
                    obj = obj[int(key)] if key.isdecimal() else obj[key]
                obj[field] = bad
                with self.assertRaises(ValueError):
                    validate(data)

    def test_media_traversal_and_missing_files_leave_the_tree_untouched(self):
        record = inventory(self.bundle)
        alternative = self.base / "other.json"
        for invalid in [
            "../unsafe.svg",
            "https://invalid.test/example.png",
            "internal.op",
            "missing.webp",
        ]:
            data = read_brief(self.source)
            data["workflows"][0]["image"] = invalid
            alternative.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                build(alternative, self.out)
            self.assertEqual(record, inventory(self.bundle))

    def test_hashes_archives_and_stale_gate(self):
        target = self.base / "repeat"
        copy = build(self.source, target)
        files = inventory(copy)
        self.assertEqual(inventory(self.bundle), files)
        audit = target / "web-audit.json"
        audit.write_text(json.dumps({"passed": False, "files": files}))
        with self.assertRaisesRegex(ValueError, "audit"):
            export(target)
        audit.write_text(json.dumps({"passed": True, "files": files}))
        first = export(target)
        checksum = digest(first)
        self.assertEqual(checksum, digest(export(target)))
        with ZipFile(first) as archive:
            self.assertEqual(archive.namelist(), list(files))
            self.assertIsNone(archive.testzip())
            self.assertIn("index.html", files)
        extra = copy / "manual"
        extra.write_text("uncommitted change")
        with self.assertRaises(ValueError):
            export(target)
        with self.assertRaises(ValueError):
            build(self.source, target)
        self.assertTrue(extra.is_file())

    def test_comparison_is_a_real_single_layer_revision(self):
        import xml.etree.ElementTree as ET

        from artwork import BLUE, RED, coastline

        assets = self.bundle / "assets"
        source = json.loads((assets / "coast.op").read_bytes())
        before, old = coastline(BLUE)
        after, current = coastline(RED)
        self.assertEqual(source, current)
        original, edited = (
            old["children"][0]["children"],
            source["children"][0]["children"],
        )
        changes = [(a, b) for a, b in zip(original, edited, strict=True) if a != b]
        self.assertEqual(len(changes), 1)
        ((a, b),) = changes
        self.assertEqual(b["id"], "Sun")
        self.assertEqual({**a, "fill": b["fill"]}, b)
        for name, expected in [("coast-blue.svg", before), ("coast-red.svg", after)]:
            data = (assets / name).read_text()
            self.assertEqual(data, expected)
            self.assertEqual(len(ET.fromstring(data)), len(edited))
        self.assertEqual(len(list(assets.glob("*.svg"))), 6)
        self.assertFalse(list(assets.glob("*.webp")))

    def test_fonts_ship_with_complete_licenses(self):
        from fontTools.ttLib import TTFont

        from bundle import FONTS, ROOT

        for family in FONTS:
            notice = f"OFL-{family.lower()}.txt"
            assets = self.bundle / "assets"
            with TTFont(assets / f"{family}.woff2") as font:
                self.assertEqual(font.flavor, "woff2")
                self.assertTrue(font.getBestCmap())
            self.assertEqual(
                (ROOT / "packaging/shared/fonts" / notice).read_bytes(),
                (assets / notice).read_bytes(),
            )
            self.assertIn(
                "SIL OPEN FONT LICENSE", (assets / notice).read_text().upper()
            )

    def test_custom_local_images(self):
        from PIL import Image

        folder = self.base / "local"
        media = folder / "media"
        media.mkdir(parents=True)
        brief = read_brief(self.source)
        brief["artwork"] = "local"
        brief["mark"] = "symbol.png"
        for i, mode in enumerate(brief["workflows"]):
            mode["image"] = f"study-{i}.png"
        names = ["symbol.png", *(m["image"] for m in brief["workflows"])]
        for i, view in enumerate(brief["compare"]["variants"]):
            view["image"] = view["file"] = f"view-{i}.png"
            names.append(view["image"])
        for i, name in enumerate(names):
            Image.new("RGB", (160, 90), (i * 15, 80, 45)).save(media / name)
        path = folder / "site-brief.json"
        path.write_text(json.dumps(brief))
        deployed = build(path, folder)
        for name in names:
            self.assertEqual(digest(media / name), digest(deployed / "assets" / name))
        brief["mark"] = "../symbol.png"
        path.write_text(json.dumps(brief))
        with self.assertRaises(ValueError):
            build(path, folder)

    def test_prices_and_placeholder_detection(self):
        self.assertEqual(money(1200), "$12")
        self.assertEqual(money(1248), "$12.48")
        for term in ["LoRem", "Acme Corp", "todo", "https://example.com/path"]:
            self.assertTrue(FILLER.search(term))

    def test_review_requires_real_frames_and_current_hashes(self):
        directory = self.base / "review"
        evidence = directory / "evidence"
        evidence.mkdir(parents=True)
        public = directory / "deploy-bundle"
        public.mkdir()
        (public / "index.html").write_text("fixture")
        image = evidence / "test.svg"
        shutil.copyfile(self.bundle / "assets/folds.svg", image)
        files = inventory(public)
        index = {
            "frames": [{"file": image.name, "sha256": digest(image)}],
            "files": files,
        }
        (directory / "qa-index.json").write_text(json.dumps(index))
        (directory / "web-audit.json").write_text(
            json.dumps({"passed": True, "files": files})
        )
        worksheet(directory, index)
        path = directory / "review-input.json"
        with self.assertRaisesRegex(ValueError, "reviewer"):
            publish(directory, path)
        notes = json.loads(path.read_text())
        notes.update(reviewer="Self", buyer="Studio", swap="Native file")
        frame = notes["frames"][0]
        frame.update(
            proof="Title", action="Edit", finding="Check type", verdict="revise"
        )
        path.write_text(json.dumps(notes))
        with self.assertRaisesRegex(ValueError, "revisions"):
            publish(directory, path)
        frame["verdict"] = "pass"
        path.write_text(json.dumps(notes))
        self.assertTrue(publish(directory, path).is_file())
        image.write_bytes(b"updated")
        with self.assertRaisesRegex(ValueError, "stale"):
            publish(directory, path)

    def test_complete_blueprints(self):
        from check_mcp import blueprints

        rows = blueprints()
        self.assertEqual(len({row["id"] for row in rows}), 6)
        self.assertEqual(len({row["pattern"]["action"] for row in rows}), 6)
        for row in rows:
            self.assertGreaterEqual(len(row["pattern"]["sequence"]), 4)
            self.assertGreaterEqual(len(row["pattern"]["interactions"]), 2)

    def test_live_audit_negative_controls_and_mail_handoff(self):
        errors = []
        with launch(self.out) as (browser, url):
            page = viewport(browser, url, DESKTOP, errors)
            settle(page)
            self.assertFalse(page.evaluate(INSPECT)["issues"])
            page.locator(".prime").click()
            page.locator("#org").fill("Lime & Oil")
            page.locator("#email").fill("studio@example.test")
            page.locator("button[type=submit]").click()
            self.assertIn(
                "Lime%20%26%20Oil", page.locator("#send").get_attribute("href")
            )
            page.keyboard.press("Escape")
            page.evaluate("""() => {
              document.querySelector("h1").style.cssText="color:#fafafa;font-family:serif";
              const grid=document.createElement("div");
              grid.style.cssText="display:flex;width:2000px";
              grid.innerHTML='<article style="width:600px"><h3>Label</h3><p>Text</p></article>'.repeat(3);
              document.body.append(grid);
            }""")
            problems = str(page.evaluate(INSPECT)["issues"])
            for flag in ["Low contrast", "Equal card row", "Horizontal overflow"]:
                self.assertIn(flag, problems)
            session = page.context.new_cdp_session(page)
            session.send("DOM.enable")
            session.send("CSS.enable")
            with self.assertRaisesRegex(ValueError, "substitution"):
                glyphs(session, "h1")
            page.close()
            self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
