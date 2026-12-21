"""Audit the saved PPTX, native workbook and OpenPencil boards against the CSV and facts.md."""

import argparse
import json
from collections import Counter
from dataclasses import dataclass
from io import BytesIO
from itertools import combinations
from math import hypot, isclose
from pathlib import Path
from zipfile import ZipFile

from pptx import Presentation
from pptx.enum.chart import XL_DATA_LABEL_POSITION
from pptx.enum.dml import MSO_COLOR_TYPE
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
from pptx.oxml.ns import qn

from audit_math import expectations, numbers, read_ledger
from print_looks import LOOKS
from validate_deck import require
from verify_pptx import check_package, sheet


@dataclass
class Mark:
    kind: str
    color: str
    x: float
    y: float
    w: float
    h: float

    @property
    def center(self):
        return self.x + self.w / 2, self.y + self.h / 2


def close(a, b):
    return isclose(a, b, rel_tol=1e-5, abs_tol=0.001)


def check_marks(marks, page, f, look, tiers):
    accent = look.focus(page)
    old, now = f["history"][-2:]

    def check(name, kind, color):
        m = marks[name]
        require(
            m.kind == kind and m.color == color and min(m.w, m.h) > 0,
            f"Wrong mark {name} on P{page}",
        )
        if kind == "ellipse":
            require(close(m.w, m.h), f"Distorted circle {name}")
        return m

    expected = set()
    if page == 1 and "Month 0" in marks:
        expected.add("Month 5")
        bars = [
            check(f"Month {i}", "rectangle", accent if i == 5 else look.slate)
            for i in range(6)
        ]
        for bar, rec in zip(bars, f["history"], strict=True):
            require(
                close(bar.h / bars[0].h, rec["revenue"] / f["history"][0]["revenue"])
                and close(bar.y + bar.h, bars[0].y + bars[0].h),
                "Monthly column scale",
            )
    elif page == 2:
        expected = {f"Dot {i}" for i in range(f["dots"])}
        dots = [
            check(f"Dot {i}", "ellipse", accent if i < f["dots"] else look.shade)
            for i in range(100)
        ]
        require(sum(key.startswith("Dot ") for key in marks) == 100, "Dot count")
        for i, dot in enumerate(dots):
            require(
                close(dot.x, dots[i % 10].x)
                and close(dot.y, dots[i // 10 * 10].y)
                and close(dot.w, dots[0].w),
                "Dot grid",
            )
        for a, b in combinations(dots, 2):
            require(hypot(a.x - b.x, a.y - b.y) >= a.w, "Overlapping dots")
    elif page == 3:
        expected.add(f"Area {now['leader']}")
        circles = tiers == "circles"
        kind = "ellipse" if circles else "rectangle"
        areas = [
            check(f"Area {i}", kind, look.tier_color(i, now["leader"]))
            for i in range(3)
        ]
        total = sum(m.w * m.h for m in areas)
        for i, area in enumerate(areas):
            require(
                isclose(
                    area.w * area.h / total,
                    now["tiers"][i] / now["revenue"],
                    rel_tol=0.0002,
                ),
                "Tier area must be proportional to unrounded revenue",
            )
        if circles:
            for a, b in combinations(areas, 2):
                require(
                    hypot(a.center[0] - b.center[0], a.center[1] - b.center[1])
                    >= (a.w + b.w) / 2,
                    "Circle overlap",
                )
        else:
            left = 34
            for m in areas:
                require(
                    close(left, m.x)
                    and close(m.y, areas[0].y)
                    and close(m.h, areas[0].h),
                    "Gap or overlap in segmented area",
                )
                left += m.w
            require(close(left, 926), "Segmented area must span the print field")
    elif page == 4:
        values = old["cac"] + now["cac"]
        for i in range(3):
            expected.add(f"New {i}")
            a = check(f"Old {i}", "ellipse", look.dim)
            b = check(f"New {i}", "ellipse", accent)
            core = check(f"Core {i}", "ellipse", look.ink)
            track = check(f"Track {i}", "rectangle", look.track)
            require(
                track.x <= min(a.center[0], b.center[0])
                and track.x + track.w >= max(a.center[0], b.center[0])
                and close(track.center[1], a.center[1]),
                "Dumbbell track",
            )
            require(
                close(a.center[0], core.center[0])
                and close(a.center[1], core.center[1])
                and core.w < a.w
                and close(a.center[1], b.center[1]),
                "Dumbbell alignment",
            )
            for dot, value in [(a, old["cac"][i]), (b, now["cac"][i])]:
                expected_x = 204 + 407 * (value - min(values)) / max(
                    1, max(values) - min(values)
                )
                require(close(dot.center[0], expected_x), "Dumbbell scale")
            if old["cac"][i] != now["cac"][i]:
                line = check(f"Link {i}", "rectangle", look.dim)
                require(
                    close(line.w, abs(a.center[0] - b.center[0]))
                    and close(line.x, min(a.center[0], b.center[0]))
                    and close(line.center[1], a.center[1]),
                    "Disconnected dumbbell",
                )
    elif page == 5:
        for i, key in enumerate(["spend", "customers"]):
            expected.add(f"Focus share {i}")
            a = check(f"Focus share {i}", "rectangle", accent)
            b = check(f"Rest share {i}", "rectangle", look.pale)
            require(
                close(a.x + a.w, b.x)
                and close(a.w + b.w, 892)
                and close(a.w, 892 * now[key][now["best"]] / sum(now[key])),
                "Share bar mismatch",
            )
    elif page == 7:
        for i, n in enumerate([f["base_new"], f["stress_new"]]):
            if n:
                if not i:
                    expected.add("Capacity 0")
                bar = check(
                    f"Capacity {i}", "rectangle", accent if not i else look.counter
                )
                require(close(bar.w, 428 * n / f["base_new"]), "Scenario bar mismatch")
            else:
                require(f"Capacity {i}" not in marks, "False capacity")
    elif page == 8:
        expected.add("Owner rule")
        check("Owner rule", "rectangle", look.flare)
    require(
        {key for key, m in marks.items() if m.color == accent} == expected,
        f"Unexpected accent on P{page}",
    )


def check_excel(chart, history, filename, look):
    part = chart.part.chart_workbook.xlsx_part
    with ZipFile(BytesIO(part.blob)) as z:
        require(
            [n for n in z.namelist() if n.startswith("xl/worksheets/")]
            == ["xl/worksheets/sheet1.xml"],
            "Unexpected Excel sheets",
        )
        require(
            b"<f>" not in z.read("xl/worksheets/sheet1.xml"),
            "Expected literal workbook values",
        )
    values = [r["revenue"] for r in history]
    labels = [f"{int(r['month'][-2:])} 月" for r in history]
    wanted = {
        "A1": "类别",
        "B1": "订阅收入（万元）",
        "A9": f"示例订阅平台模拟经营数据  {history[-1]['month']}    {filename}",
        "A10": "订阅收入为企业版、团队版和入门版之和，单位为万元人民币。",
    }
    for i, (cat, value) in enumerate(zip(labels, values, strict=True), 2):
        wanted[f"A{i}"], wanted[f"B{i}"] = cat, value
    require(sheet(part.blob) == wanted, "Embedded workbook or provenance mismatch")
    require(
        len(chart.series) == 1
        and len(chart.plots) == 1
        and not chart.has_legend
        and chart.plots[0].data_labels.show_value
        and chart.plots[0].data_labels.position == XL_DATA_LABEL_POSITION.OUTSIDE_END
        and chart.value_axis.minimum_scale == 0,
        "Expected one directly labeled native series",
    )
    series = chart.series[0]
    require(
        list(series.values) == values
        and list(chart.plots[0].categories) == labels
        and series.name == wanted["B1"],
        "Chart cache differs",
    )
    require(
        series._element.xpath(".//c:f/text()")
        == ["Sheet1!$B$1", "Sheet1!$A$2:$A$7", "Sheet1!$B$2:$B$7"],
        "Excel linkage differs",
    )
    require(
        [str(pt.format.fill.fore_color.rgb) for pt in series.points]
        == [look.slate] * 5 + [look.flare],
        "Chart title and native data points disagree",
    )
    return {
        "values": values,
        "months": labels,
        "cells": len(wanted),
        "range": "Sheet1!B2:B7",
    }


def text_audit(page, text, wanted, highlights, focus):
    require(
        highlights == [focus], f"P{page} title focus {highlights} should be {focus}"
    )
    for role, expected in wanted.items():
        require(
            role in text and numbers(text[role]) == expected,
            f"P{page} {role}: expected {expected}, got {text.get(role)}",
        )
    for role, value in text.items():
        require(
            role in wanted or not numbers(value), f"P{page} unverified number in {role}"
        )
    return sum(len(numbers(value)) for value in text.values())


def ppt_read(slide, n, f, table, filename, report, look, tiers):
    require(
        str(slide.background.fill.fore_color.rgb) == look.ground(n), f"P{n} wrong paper"
    )
    accent = look.focus(n)
    texts, marks, highlights = {}, {}, []
    require(len({s.name for s in slide.shapes}) == len(slide.shapes), "Duplicate shape")
    for s in slide.shapes:
        if s.has_chart:
            require(n == 1 and "excel" not in report, "Unexpected chart")
            report["excel"] = check_excel(s.chart, f["history"], filename, look)
        elif s.has_table:
            require(n == 6 and "table_cells" not in report, "Unexpected table")
            require(
                [[c.text for c in row.cells] for row in s.table.rows] == table,
                "Native table mismatch",
            )
            report["table_cells"] = sum(map(len, table))
            for i, row in enumerate(s.table.rows):
                for j, c in enumerate(row.cells):
                    red = (
                        str(c.text_frame.paragraphs[0].runs[0].font.color.rgb) == accent
                    )
                    require(red == ((i, j) == (4, 2)), "Financial focus mismatch")
        elif s.shape_type == MSO_SHAPE_TYPE.TEXT_BOX:
            texts[s.name] = s.text
            for para in s.text_frame.paragraphs:
                for run in para.runs:
                    require(
                        run.font.color.type == MSO_COLOR_TYPE.RGB,
                        f"Unexpected unstyled text P{n} {s.name}",
                    )
                    if s.name == "Title":
                        color = str(run.font.color.rgb)
                        require(
                            color in (accent, look.text(n)),
                            f"P{n} unexpected title color",
                        )
                        if color == accent:
                            highlights.append(run.text)
                    if s.name in (
                        "Revenue total",
                        "Renewal share",
                        "Contribution",
                        "Volume 0",
                        "Budget",
                    ):
                        require(run.font.name == look.face, f"P{n} wrong display font")
                        require(
                            str(run.font.color.rgb)
                            == (look.hot if n == 6 else look.reverse),
                            f"P{n} wrong display color",
                        )
        else:
            require(
                s.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE and not s.text,
                "Unexpected shape or hidden copy",
            )
            kind = {MSO_SHAPE.OVAL: "ellipse", MSO_SHAPE.RECTANGLE: "rectangle"}[
                s.auto_shape_type
            ]
            marks[s.name] = Mark(
                kind,
                str(s.fill.fore_color.rgb),
                s.left.pt,
                s.top.pt,
                s.width.pt,
                s.height.pt,
            )
    # Account for all DrawingML text nodes, including fields and table text.
    all_text = list(texts.values()) + (
        [cell for row in table for cell in row] if n == 6 else []
    )
    actual = [t.text or "" for t in slide._element.iter(qn("a:t"))]
    require(
        Counter("".join(actual)) == Counter("".join(all_text)),
        f"Unexpected XML text P{n}",
    )
    require(
        slide.has_notes_slide
        and numbers(slide.notes_slide.notes_text_frame.text)
        == numbers(f["history"][-1]["month"] + " " + filename),
        "Incorrect notes citation",
    )
    check_marks(marks, n, f, look, tiers)
    return texts, highlights, marks


def board_read(board, n, f, table, look, tiers):
    require(
        board["fill"] == [{"type": "solid", "color": "#" + look.ground(n)}],
        "Board background",
    )
    require(
        (board.get("role") == "editorial-ink") == (n in (1, 2, 4, 7, 8)),
        "Wrong ink role",
    )
    texts, marks, highlights = {}, {}, []
    require(
        board["type"] == "frame" and (board["width"], board["height"]) == (2880, 1620),
        "Board dimensions",
    )
    columns = {col[0]: col for col in zip(*table, strict=True)} if n == 6 else {}
    for node in board["children"]:
        role = node["name"]
        require(
            node.get("visible", True) and not node.get("children"),
            "Unexpected hidden or nested object",
        )
        if node["type"] == "text":
            raw = node["content"]
            runs = (
                raw
                if isinstance(raw, list)
                else [{"text": raw, "fill": node["fill"][0]["color"]}]
            )
            value = "".join(r["text"] for r in runs)
            accent = [r["text"] for r in runs if r["fill"] == "#" + look.focus(n)]
            if role in columns:
                col = columns.pop(role)
                require(
                    value == "\n".join(col)
                    and accent == (["\n" + col[-1]] if role == table[0][2] else []),
                    f"OpenPencil table column {role}",
                )
            else:
                require(role not in texts, "Duplicate text")
                texts[role] = value
                if role == "Title":
                    require(
                        all(
                            r["fill"][1:] in (look.focus(n), look.text(n)) for r in runs
                        ),
                        "Title color",
                    )
                    highlights.extend(accent)
        else:
            require(
                node["type"] in ("ellipse", "rectangle"), "Expected editable vectors"
            )
            require(
                role not in marks or role in ("Header", "Row rule"), "Duplicate mark"
            )
            marks[role] = Mark(
                node["type"],
                node["fill"][0]["color"][1:],
                *(node[k] / 3 for k in ["x", "y", "width", "height"]),
            )
    require(not columns, "Missing table column")
    if n == 1:
        labels = {
            node["name"]: node for node in board["children"] if node["type"] == "text"
        }
        require(
            texts.pop("Periods").split()
            == [rec["month"][-2:] + "月" for rec in f["history"]],
            "OpenPencil monthly axis",
        )
        for i, rec in enumerate(f["history"]):
            require(
                texts.pop(f"Value {i}") == str(rec["revenue"]),
                "OpenPencil monthly value",
            )
            require(f"Month {i}" in marks, "Missing revenue bar")
            bar = marks[f"Month {i}"]
            value = labels[f"Value {i}"]
            require(
                value["y"] + value["height"] <= 3 * bar.y
                and labels["Periods"]["y"] >= 3 * (bar.y + bar.h)
                and close(value["x"] + value["width"] / 2, 3 * bar.center[0]),
                "Expected value above and month below each column",
            )
    check_marks(marks, n, f, look, tiers)
    return texts, highlights, marks


def verify(csv, facts, pptx, op, look=None, tiers=None):
    f = read_ledger(csv, facts)
    checks, focus, table = expectations(f)
    report = {"period": f["history"][-1]["month"], "slides": []}
    with ZipFile(pptx) as z:
        check_package(z)
        require(
            sum(n.endswith(".xlsx") for n in z.namelist()) == 1,
            "Expected a single workbook",
        )
    native = Presentation(pptx)
    doc = json.loads(op.read_text(encoding="utf-8"))
    boards = doc["pages"][0]["children"]
    require(
        len(native.slides) == len(boards) == 8
        and len(doc["pages"]) == 1
        and not doc.get("children"),
        "Page count",
    )
    paper = str(native.slides[0].background.fill.fore_color.rgb)
    detected = next((k for k, v in LOOKS.items() if v.ink == paper), None)
    require(
        detected and (not look or look == detected),
        "Unrecognized or unexpected print look",
    )
    look = LOOKS[detected]
    mode = (
        "circles"
        if any(n["type"] == "ellipse" for n in boards[2]["children"])
        else "blocks"
    )
    require(not tiers or tiers == mode, "Wrong allocation chart")
    report.update(look=detected, tiers=mode)
    require(
        (native.slide_width.pt, native.slide_height.pt) == (960, 540),
        "Wrong slide size",
    )
    for i, (slide, board, expected, lock) in enumerate(
        zip(native.slides, boards, checks, focus, strict=True), 1
    ):
        ppt, pr, pm = ppt_read(slide, i, f, table, csv.name, report, look, mode)
        op_text, orr, om = board_read(board, i, f, table, look, mode)
        require(
            ppt == op_text and board["name"] == f"{i:02}  {ppt['Title']}",
            f"Copy mismatch on board {i}",
        )
        for name, mark in pm.items():
            other = om[name]
            require(
                mark.kind == other.kind
                and mark.color == other.color
                and all(
                    close(getattr(mark, k), getattr(other, k))
                    for k in ("x", "y", "w", "h")
                ),
                f"Mark parity {name}",
            )
        count = text_audit(i, ppt, expected, pr, lock)
        text_audit(i, op_text, expected, orr, lock)
        report["slides"].append(
            {
                "page": i,
                "title": ppt["Title"],
                "focus": lock,
                "paper": "#" + look.ground(i),
                "highlight": "#" + look.focus(i),
                "text_numbers_per_format": count,
                "vector_marks": len(pm),
            }
        )
    require("excel" in report and "table_cells" in report, "Missing native evidence")
    report.update(
        dots=[f["dots"], 100 - f["dots"]],
        tier_values=f["history"][-1]["tiers"],
        tier_percent=f["tier_shares"],
        cac_change=f["cac_change"],
        discrepancies=0,
        part_to_whole="100%",
        verified=True,
    )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ["csv", "facts", "pptx", "op"]:
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--look", choices=LOOKS)
    parser.add_argument("--tiers", choices=["blocks", "circles"])
    print(json.dumps(verify(**vars(parser.parse_args())), ensure_ascii=False, indent=2))
