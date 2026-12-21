"""Offline swap, numerical tampering, visual diagnostic and native object regressions."""

import csv
import json
import unittest
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.util import Pt

from build_pro_pptx import build
from export_op_deck import export
from monthly_facts import compute, write_facts
from monthly_layout import monthly_pages
from print_looks import LOOKS
from validate_deck import HERE
from verify_facts import verify


def change_chart(frame, value, fmt):
    data = CategoryChartData(number_format=fmt)
    data.categories = list(frame.chart.plots[0].categories)
    for i, series in enumerate(frame.chart.series):
        values = list(series.values)
        if i == 0:
            values[-1] = value
        data.add_series(series.name, values, fmt)
    frame.chart.replace_data(data)


def graphs(doc, page):
    return [s for s in doc.slides[page - 1].shapes if s.has_chart]


def named(doc, page, name):
    return next(s for s in doc.slides[page - 1].shapes if s.name == name)


class MonthlyTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.source = root / "input.csv"
        self.facts = root / "facts.md"
        self.pptx = root / "demo.pptx"
        self.op = root / "demo.op"
        self.source.write_bytes((HERE / "data/month1_raw.csv").read_bytes())

    def generate(self, look="signal", tiers="blocks"):
        f = compute(self.source)
        write_facts(self.source, self.facts, f)
        pages = monthly_pages(f, self.source.name, look, tiers)
        build(pages, self.pptx)
        export(pages, self.op)

    def audit(self):
        return verify(self.source, self.facts, self.pptx, self.op)

    def test_swap(self):
        self.generate()
        first = self.audit()
        self.source.write_bytes((HERE / "data/month2_raw.csv").read_bytes())
        self.generate()
        second = self.audit()
        self.assertEqual([first["dots"], second["dots"]], [[64, 36], [70, 30]])
        self.assertEqual(
            [first["excel"]["values"][-1], second["excel"]["values"][-1]], [500, 560]
        )
        self.assertEqual(
            [first["slides"][2]["focus"], second["slides"][2]["focus"]],
            ["企业版", "团队版"],
        )
        self.assertEqual(
            [first["slides"][7]["focus"], second["slides"][7]["focus"]],
            ["伙伴推荐", "内容营销"],
        )
        self.assertEqual(second["cac_change"], [300, -1000, -400])
        self.assertEqual(second["table_cells"], 20)

    def test_print_looks_preserve_data_and_scale(self):
        reference = None
        for look, colors in LOOKS.items():
            self.generate(look)
            data = self.audit()
            if reference is None:
                reference = self.facts.read_bytes()
            self.assertEqual(data["look"], look)
            self.assertEqual(data["tiers"], "blocks")
            self.assertEqual(self.facts.read_bytes(), reference)
            self.assertEqual(data["tier_percent"], ["52.0", "32.0", "16.0"])
            self.assertEqual(
                [s["paper"][1:] for s in data["slides"]],
                [
                    colors.ink,
                    colors.hot,
                    colors.paper,
                    colors.ink,
                    colors.stone,
                    colors.paper,
                    colors.hot,
                    colors.ink,
                ],
            )
            doc = Presentation(self.pptx)
            for page, role in [
                (1, "Revenue total"),
                (2, "Renewal share"),
                (6, "Contribution"),
                (7, "Volume 0"),
                (8, "Budget"),
            ]:
                run = named(doc, page, role).text_frame.paragraphs[0].runs[0]
                self.assertGreaterEqual(run.font.size.pt, 200)
                self.assertEqual(run.font.name, colors.face)
            with self.assertRaises(ValueError):
                verify(self.source, self.facts, self.pptx, self.op, look="invalid")

    def test_area_circles_remain_proportional(self):
        self.generate("signal", "circles")
        self.assertEqual(self.audit()["tiers"], "circles")
        doc = Presentation(self.pptx)
        area = named(doc, 3, "Area 2")
        area.left, area.top = named(doc, 3, "Area 0").left, named(doc, 3, "Area 0").top
        doc.save(self.pptx)
        with self.assertRaises(ValueError):
            self.audit()

    def test_largest_remainder_and_ink_integrity(self):
        self.source.write_text(
            self.source.read_text().replace("260,160,80,320", "150,150,150,320")
        )
        self.generate("marine")
        shares = self.audit()["tier_percent"]
        self.assertEqual(shares, ["33.4", "33.3", "33.3"])
        self.assertEqual(sum(map(Decimal, shares)), 100)
        original = self.op.read_bytes()
        for field, value in [
            ("role", "plain"),
            ("fill", [{"type": "solid", "color": "#FFFFFF"}]),
        ]:
            doc = json.loads(original)
            doc["pages"][0]["children"][1][field] = value
            self.op.write_text(json.dumps(doc))
            with self.assertRaises(ValueError):
                self.audit()

    def test_other_month_decline_and_year_rollover(self):
        rows = list(csv.reader(self.source.read_text().splitlines()))
        for i, row in enumerate(rows[1:], 7):
            row[0] = f"2027-{i:02}"
        rows[-1][1:5] = ["113", "81", "131", "180"]
        rows[-1][6:12] = ["16", "71", "20", "88", "18", "90"]
        with self.source.open("w", newline="") as out:
            csv.writer(out).writerows(rows)
        self.generate()
        report = self.audit()
        self.assertEqual(report["dots"], [55, 45])
        self.assertEqual(report["slides"][2]["focus"], "入门版")
        self.assertEqual(report["slides"][7]["focus"], "付费广告")
        self.assertIn("1 月 5 日", report["slides"][7]["title"])
        self.assertEqual(compute(self.source)["growth"], "-18.8")
        self.assertEqual(compute(self.source)["next_month"], "2028-01")

    def test_input_errors(self):
        initial = self.source.read_text()
        for old, new in [
            ("2026-09", "2026-08"),
            ("2026-09", "2026-91"),
            ("320,110", "501,110"),
            ("12,100", "12,0"),
            ("24,80", "24,-5"),
            ("enterprise_wan", "unrelated"),
        ]:
            with self.subTest(new=new), self.assertRaises(ValueError):
                self.source.write_text(initial.replace(old, new))
                compute(self.source)

    def test_markdown_mismatch(self):
        self.generate()
        original = self.facts.read_text()
        for old, new in [("64.0%，", "74.0%，"), ('"dots": 64', '"dots": 63')]:
            self.facts.write_text(original.replace(old, new))
            with self.assertRaises(ValueError):
                self.audit()

    def test_native_tampering(self):
        self.generate()
        raw = self.pptx.read_bytes()
        for test in ["title", "table", "workbook", "area", "mark", "dot", "extra"]:
            self.pptx.write_bytes(raw)
            doc = Presentation(self.pptx)
            if test == "title":
                named(doc, 1, "Title").text_frame.paragraphs[0].runs[
                    1
                ].text = "订阅收入达 510 万元"
            elif test == "table":
                named(doc, 6, "Financials").table.cell(4, 2).text = "330"
            elif test == "workbook":
                change_chart(graphs(doc, 1)[0], 999, "0")
            elif test == "area":
                named(doc, 3, "Area 1").width += Pt(2)
            elif test == "mark":
                named(doc, 4, "New 1").left += Pt(7)
            elif test == "dot":
                named(doc, 2, "Dot 0").left += Pt(1)
            else:
                doc.slides[1].shapes.add_textbox(0, 0, Pt(100), Pt(40)).text = "25%"
            doc.save(self.pptx)
            with self.subTest(test=test), self.assertRaises(ValueError):
                self.audit()

    def test_board_tampering(self):
        self.generate()
        raw = self.op.read_text()
        for n, role, key, value in [
            (1, "Value 5", "y", 1400),
            (2, "Dot 1", "fill", [{"type": "solid", "color": "#C5CBD4"}]),
            (3, "Area 0", "width", 100),
            (4, "Delta 1", "content", "-800"),
            (5, "Focus share 1", "width", 300),
            (6, "10 月", "content", "12 月"),
        ]:
            doc = json.loads(raw)
            nodes = doc["pages"][0]["children"][n - 1]["children"]
            next(node for node in nodes if node["name"] == role)[key] = value
            self.op.write_text(json.dumps(doc))
            with self.subTest(role=role), self.assertRaises(ValueError):
                self.audit()

    def test_small_remainder_stays_with_its_label(self):
        self.source.write_text(
            self.source.read_text().replace("12,100,16,80,24,80", "90,900,5,20,5,20")
        )
        self.generate()
        self.audit()
        doc = Presentation(self.pptx)
        for i in range(2):
            label = named(doc, 5, f"Rest {i}")
            share = named(doc, 5, f"Rest percent {i}")
            self.assertEqual(label.top, share.top)
            self.assertLessEqual(label.left + label.width, share.left)
            self.assertLess(
                share.top + share.height, named(doc, 5, f"Rest share {i}").top
            )

    def test_csv_digest_and_ledger(self):
        self.generate()
        # Change bytes without changing any quantity.
        self.source.write_bytes(b"\xef\xbb\xbf" + self.source.read_bytes())
        with self.assertRaisesRegex(ValueError, "digest"):
            self.audit()

    def test_native_edits_survive_save(self):
        self.generate()
        doc = Presentation(self.pptx)
        title = named(doc, 1, "Title")
        title.text_frame.paragraphs[0].runs[0].text = "Sample"
        change_chart(graphs(doc, 1)[0], 473, "0")
        named(doc, 6, "Financials").table.cell(0, 0).text = "Test"
        doc.save(self.pptx)
        edited = Presentation(self.pptx)
        self.assertIn("Sample", named(edited, 1, "Title").text)
        self.assertEqual(graphs(edited, 1)[0].chart.series[0].values[-1], 473)
        self.assertEqual(named(edited, 6, "Financials").table.cell(0, 0).text, "Test")


if __name__ == "__main__":
    unittest.main()
