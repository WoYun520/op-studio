"""Offline checks of contracts, reference arithmetic and native editing behavior."""

import base64
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.util import Pt

from build_pro_pptx import build
from export_op_deck import export
from layout import pages
from stage import describe, render_plates
from validate_deck import HERE, SCHEMA, read, validate
from verify_pptx import check_package, sheet, verify


class ProDeckTests(unittest.TestCase):
    def setUp(self):
        self.deck = read(HERE / "deck.json")
        self.slides = self.deck["slides"]

    def test_reference_coverage(self):
        layouts = SCHEMA["$defs"]["slide"]["properties"]["layout"]["enum"]
        self.assertCountEqual(layouts, [s["layout"] for s in self.slides])
        self.assertEqual(len(set(layouts)), 12)

    @patch("layout.latin", return_value=None)
    def test_kpi_fallback_widths(self, _):
        self.deck["slides"] = [self.slides[1]]
        plan = pages(self.deck, None)
        self.assertEqual(sum(e.name == "Value" for e in plan[0].items), 4)

    def test_op_layers_and_line_heights(self):
        self.deck["slides"] = [self.slides[i] for i in (4, 5, 8, 10)]
        # A short table exercises row heights above the native line-height limit.
        del self.slides[8]["content"]["table"]["rows"][2:-1]
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "boards.op"
            plan = pages(self.deck, path.parent)
            render_plates(plan, path.parent / "plates")
            export(plan, path)
            boards = json.loads(path.read_text())["pages"][0]["children"]
            for board, page in zip(boards, plan):
                *layers, plate = board["children"]
                self.assertTrue(plate["locked"])
                self.assertEqual(plate["name"], page.plate.stem)
                data = plate["fill"][0]["url"].split(",", 1)[1]
                self.assertEqual(base64.b64decode(data), page.plate.read_bytes())
                for i, node in enumerate(layers):
                    if node["type"] == "text":
                        self.assertLessEqual(node["lineHeight"], 4)
                    if node["type"] == "rectangle" and node["height"] > 10:
                        # Native OpenPencil renders the first child on top.
                        self.assertTrue(
                            any(
                                n["type"] == "text"
                                and node["x"] <= n["x"] < node["x"] + node["width"]
                                and node["y"] <= n["y"] < node["y"] + node["height"]
                                for n in layers[:i]
                            ),
                            node["name"],
                        )
            self.assertEqual(
                sum(n["name"] == "预算项" for n in boards[2]["children"]), 3
            )

    def test_invalid_blueprints(self):
        for index, change in [
            (2, lambda p: p["content"]["chart"]["categories"].pop()),
            (3, lambda p: p["refs"].pop()),
            (4, lambda p: p["content"]["table"]["rows"][0].pop()),
            (6, lambda p: p.update(photo="missing")),
            (7, lambda p: p["content"].update(unused="no")),
            (8, lambda p: p.update(title="占位文案")),
            (10, lambda p: p["content"]["phases"][0].update(start=3)),
        ]:
            with self.subTest(page=index + 1), self.assertRaises(ValueError):
                deck = read(HERE / "deck.json")
                change(deck["slides"][index])
                validate(deck)

    def test_source_arithmetic(self):
        current, prior = [
            s["values"] for s in self.slides[2]["content"]["chart"]["series"]
        ]
        self.assertAlmostEqual(sum(current), 1200)
        self.assertAlmostEqual(sum(prior), 960)
        growth = sum(current[2:]) / sum(current[:2]) - 1
        self.assertIn(f"{growth:.1%}", self.slides[2]["title"])
        self.assertIn(
            f"{current[3] / prior[3] - 1:.1%}",
            self.slides[2]["content"]["points"][2][1],
        )
        left, right = self.slides[3]["content"]["charts"]
        self.assertAlmostEqual(sum(left["series"][0]["values"]), current[3] * 100)
        usage = dict(zip(right["categories"], right["series"][0]["values"]))
        self.assertAlmostEqual(sum(usage.values()), 1)
        self.assertAlmostEqual(usage["每天"] + usage["每周"], 0.75)
        self.assertEqual(f"{1 - 30 / 40:.1%}", self.slides[6]["content"]["value"])

    def test_pilot_cost_and_sensitivity(self):
        rates = self.slides[4]["content"]["table"]["rows"]
        for col in (1, 2, 3):
            cost = 20 * float(rates[1][col][1:]) + 2 * float(rates[3][col][1:])
            self.assertEqual(f"${cost:,.2f}", rates[4][col])
        budget = self.slides[8]["content"]
        rows = budget["table"]["rows"]

        def value(row):
            return float(rows[row][1].replace(",", ""))

        self.assertIn(rates[4][2][1:], rows[5][0])
        for i in (1, 2, 4, 5, 8, 9):
            label, units = rows[i][0].split("\t")
            quantity, price = units.split(" × ")
            self.assertAlmostEqual(
                float(quantity.split()[0]) * float(price), value(i), msg=label
            )
        self.assertAlmostEqual(value(1) + value(2), value(3))
        self.assertAlmostEqual(value(4) + value(5), value(6))
        total = value(3) + value(6)
        self.assertAlmostEqual(total, value(7))
        self.assertAlmostEqual(10 * 6 * 0.75 * 60, value(8))
        self.assertAlmostEqual(10 * 6 * 0.5 * 60, value(9))
        self.assertAlmostEqual(value(8) - total, value(10))
        self.assertEqual(f"{value(10) / total:.1%}", budget["metric"])
        self.assertIn(f"{total - value(9):,.2f}", budget["downside"])
        self.assertIn(f"{total / (10 * 6):.0f} 分钟", self.slides[8]["title"])
        self.assertIn(f"{total:,.2f}", self.slides[11]["content"]["options"][1][1])

    def test_stage_is_geometry_only(self):
        self.deck["slides"] = [self.slides[i] for i in (2, 4, 5, 9, 10)]
        chart, matrix, flow, steps, roadmap = map(describe, pages(self.deck, None))
        self.assertNotIn("本年", json.dumps(chart, ensure_ascii=False))
        self.assertNotIn("中型", json.dumps([matrix, flow], ensure_ascii=False))
        self.assertEqual(len(steps["steps"]), 4)
        self.assertEqual(len(flow["nodes"]), 6)
        self.assertAlmostEqual(matrix["focus"][0], 40 + 880 * (0.19 + 0.17))
        self.assertAlmostEqual(matrix["focus"][2], 880 * 0.245)
        self.assertEqual(len(roadmap["rails"]), 4)
        self.assertEqual(len(roadmap["quarters"]), 4)
        self.assertEqual(roadmap["rails"][0], [180, 34])

    def test_stage_settings_are_checked(self):
        for bad in [{"focalX": 2}, {"margin": 0}, {"split": 200}, {"text": "leak"}]:
            deck = read(HERE / "deck.json")
            deck["slides"][0]["stage"] = bad
            with self.subTest(stage=bad), self.assertRaises(ValueError):
                validate(deck)

    def test_round_trip_and_edit(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "sample.pptx"
            self.deck["slides"] = [self.slides[i] for i in (2, 3, 4, 5, 8, 10)]
            self.deck["slides"][1]["content"]["charts"][1]["kind"] = "column"
            plan = pages(self.deck, root)
            render_plates(plan, root / "plates")
            build(plan, path)
            counts = verify(plan, path)
            self.assertEqual(counts["plates"], 6)
            self.assertEqual(
                (
                    counts["charts"],
                    counts["xlsx"],
                    counts["cells"],
                    counts["bound_arrows"],
                    counts["phases"],
                ),
                (3, 3, 52, 4, 4),
            )
            op = path.with_suffix(".op")
            export(plan, op)
            self.assertEqual(
                len(json.loads(op.read_text())["pages"][0]["children"]), len(plan)
            )
            prs = Presentation(path)
            self.assertEqual(
                prs.core_properties.last_modified_by, self.deck["organization"]
            )
            with ZipFile(path) as archive:
                self.assertFalse(
                    any(
                        name.startswith(("docProps/thumbnail", "ppt/printerSettings/"))
                        for name in archive.namelist()
                    )
                )
            frame = next(s for s in prs.slides[0].shapes if s.has_chart)
            frame.width = Pt(510)
            updated = CategoryChartData()
            updated.categories = list(frame.chart.plots[0].categories)
            updated.add_series("本年", [220, 260, 300, 654.3])
            frame.chart.replace_data(updated)
            table = next(s.table for s in prs.slides[2].shapes if s.has_table)
            table.cell(0, 0).text = "已修改"
            prs.save(path)
            saved = Presentation(path)
            graph = next(s for s in saved.slides[0].shapes if s.has_chart)
            self.assertEqual(graph.width, Pt(510))
            self.assertEqual(
                sheet(graph.chart.part.chart_workbook.xlsx_part.blob)["B5"], 654.3
            )
            self.assertEqual(
                next(s.table for s in saved.slides[2].shapes if s.has_table)
                .cell(0, 0)
                .text,
                "已修改",
            )
            with self.assertRaises(ValueError):
                verify(plan, path)

    def test_user_supplied_marks(self):
        mark = "@example_handle"
        validate(self.deck, [mark], [r"@example_\w+"])
        for sample in [mark.upper(), "＠Ｅｘａｍｐｌｅ＿Ｈａｎｄｌｅ"]:
            self.slides[0]["notes"] = sample
            validate(self.deck)
            with self.assertRaisesRegex(ValueError, "Forbidden mark"):
                validate(self.deck, [mark])
            with self.assertRaisesRegex(ValueError, "Forbidden pattern"):
                validate(self.deck, patterns=[r"@example_\w+"])

    def test_office_optional(self):
        import render

        with (
            patch("render.sys.platform", "linux"),
            patch("render.shutil.which", return_value=None),
        ):
            info = render.review(None, [], "powerpoint")
            self.assertIsNone(info["renderer"])
            self.assertIn("SKIP", info["reason"])

    def test_complete_example(self):
        from build_pro_deck import run

        with TemporaryDirectory() as tmp:
            report = run(HERE / "deck.json", Path(tmp), renderer="none")
            self.assertEqual(report["xlsx"], 3)
            self.assertEqual(report["boards"], 12)
            self.assertEqual(report["cells"], 52)

    def test_broken_package(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "broken.zip"
            with ZipFile(path, "w") as z:
                z.writestr(
                    "_rels/.rels",
                    '<Relationships><Relationship Id="x" Target="gone"/></Relationships>',
                )
            with (
                ZipFile(path) as z,
                self.assertRaisesRegex(ValueError, "Broken relationship"),
            ):
                check_package(z)


if __name__ == "__main__":
    unittest.main()
