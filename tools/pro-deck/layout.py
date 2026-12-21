"""Shared page geometry in PowerPoint points. Author line breaks before either export."""

import re
from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations

from fonts import FONT, metrics
from material import footer
from validate_deck import require

INK = "0B0D10"
GRAY = "5B6472"
RED = "D9381E"
SLATE = "2D3748"
PALE = "CBD5E1"
RULE = "E5E7EB"
PAPER = "F5F6F8"
WHITE = "FFFFFF"
W, H = 960, 540
LIGHT = "CBD5E1"
SERIES = [RED, INK, PALE]


@lru_cache
def latin(bold):
    return metrics(FONT, bold, 100)


def width(text, size, bold=False):
    font = latin(bold)
    letters = "".join(ch for ch in text if ch.isascii())
    # Reserve tabular digits but keep decimal and grouping marks narrow on non-Mac hosts.
    em = (
        font.getlength(letters) / 100
        if font and letters
        else sum(
            0.29
            if ch in "., :/iIl-!"
            else 0.56
            if ch.isdigit()
            else 0.68
            if ch.isupper()
            else 0.51
            for ch in letters
        )
    )
    return size * (len(text) - len(letters) + em)


def wrap(string, size, available, bold=False):
    lines = []
    for source in string.split("\n"):
        while width(source, size, bold) > available * 0.96:
            ends = [
                m.end()
                for m in re.finditer(r"[A-Za-z0-9$.,%/+-]+|.", source)
                if width(source[: m.end()], size, bold) <= available * 0.96
            ]
            if not ends:
                break
            last = ends[-1]
            choices = [
                n
                for n in ends
                if n >= last * 0.43
                and source[n - 1] in "，。！？、）"
                and len(source[n:]) >= 4
            ]
            cut = choices[-1] if choices else last
            if source[cut] in "，。！？、）":
                cut -= 1
            if cut < 1:
                break
            lines.append(source[:cut].rstrip())
            source = source[cut:].lstrip()
        lines.append(source)
    return lines


@dataclass(frozen=True)
class Run:
    text: str
    size: float
    color: str = INK
    bold: bool = False
    family: str = FONT


def plain(rows):
    return "\n".join("".join(run.text for run in line) for line in rows)


@dataclass
class Element:
    kind: str
    name: str
    x: float
    y: float
    w: float
    h: float
    data: dict


class Page:
    def __init__(self, deck, slide, i, folder):
        self.slide, self.deck, self.folder = slide, deck, folder
        self.items = []
        self.number = i
        self.c = slide["content"]
        self.title = slide["title"]
        self.plate = None
        settings = slide.get("stage", {})
        self.margin = settings.get("margin", 40)
        self.split = settings.get(
            "split",
            {
                "cover-editorial": 432,
                "exec-summary-kpi": 346,
                "financial-table": 634,
                "case-study-photo": 461,
                "closing-cta": 574,
            }.get(slide["layout"], 480),
        )
        getattr(self, slide["layout"].replace("-", "_"))()
        for e in self.items:
            require(
                e.x >= 0 and e.y >= 0 and e.x + e.w <= W and e.y + e.h <= H,
                f"P{i} {e.name}: page bounds exceeded",
            )

        for a, b in combinations(self.items, 2):
            dx = min(a.x + a.w, b.x + b.w) - max(a.x, b.x)
            dy = min(a.y + a.h, b.y + b.h) - max(a.y, b.y)
            require(dx <= 0.01 or dy <= 0.01, f"P{i} overlap: {a.name} and {b.name}")

    def put(self, kind, name, x, y, w, h, **data):
        self.items.append(Element(kind, name, x, y, w, h, data))

    def rich(self, name, x, y, w, rows, lead, align="left", **kwargs):
        for line in rows:
            used = sum(width(r.text, r.size, r.bold) for r in line)
            require(
                used <= w,
                f"P{self.number} {name}: {used:.1f}pt exceeds {w}pt: {plain([line])}",
            )
        size = max(run.size for row in rows for run in row)
        h = max(lead, 1.24 * size) + lead * (len(rows) - 1)
        self.put("text", name, x, y, w, h, rows=rows, lead=lead, align=align, **kwargs)

    def text(
        self,
        name,
        x,
        y,
        w,
        text,
        size,
        color=INK,
        bold=False,
        align="left",
        lead=None,
        lines=1,
    ):
        seq = wrap(text, size, w, bold) if lines > 1 else text.split("\n")
        require(
            len(seq) <= lines or name == "Source",
            f"P{self.number} {name}: too many lines {seq}",
        )
        self.rich(
            name,
            x,
            y,
            w,
            [[Run(s, size, color, bold)] for s in seq],
            lead or size * 1.3,
            align,
        )

    def credits(self, x=None, right=None, folio=None, dark=False, dark_number=False):
        source = footer(self.deck, self.slide)
        x = self.margin if x is None else x
        folio = W - self.margin - 64 if folio is None else folio
        right = folio - 10 if right is None else right
        if max(width(s, 8, False) for s in source.splitlines()) > right - x:
            source = source.replace("    https://", "\nhttps://")
        self.text(
            "Source",
            x,
            501 - 11 * source.count("\n"),
            right - x,
            source,
            8,
            LIGHT if dark else GRAY,
            lead=11,
        )
        self.rich(
            "Folio",
            folio,
            499,
            64,
            [
                [
                    Run(f"{self.number:02}", 11, WHITE if dark_number else INK, True),
                    Run(
                        f"   /   {len(self.deck['slides']):02}",
                        10,
                        LIGHT if dark_number else GRAY,
                    ),
                ]
            ],
            15,
            "right",
        )

    def section(self, x, y, w=160, color=GRAY, align="left"):
        name = self.slide["section"]
        if self.slide["layout"] == "roadmap-timeline":
            name += "     " + self.c["period"]
        self.text("Section", x, y, w, name, 12, color, True, align)

    def title_box(self, x, y, w, size, color=INK, lines=1, accent=None):
        # Fit the headline to its own opening, keeping authored breaks when supplied.
        for pt in range(size, 21, -1):
            parts = self.title.split("\n")
            if len(parts) == 1 and lines > 1:
                parts = wrap(self.title, pt, w, True)
            if len(parts) <= lines and all(
                width(s, pt, True) <= w * 0.985 for s in parts
            ):
                rows = []
                for part in parts:
                    if accent and part.endswith(accent):
                        rows.append(
                            [
                                Run(part[: -len(accent)], pt, color, True),
                                Run(accent, pt, RED, True),
                            ]
                        )
                    else:
                        rows.append([Run(part, pt, color, True)])
                self.rich("Title", x, y, w, rows, pt * 1.15)
                return
        raise ValueError(f"P{self.number} shorten the headline")

    def table(self, x, y, w, h, finance=False):
        t = self.c["table"]
        self.put(
            "table",
            "Budget" if finance else "Comparison",
            x,
            y,
            w,
            h,
            table=t,
            finance=finance,
            size=14 if finance else 15,
        )

    def chart(self, x, y, w, h, chart):
        self.put(
            "chart",
            chart["label"],
            x,
            y,
            w,
            h,
            chart=chart,
            source=self.deck["sources"][chart["ref"]],
        )

    def rule(self, y, x, w, color=RULE):
        self.put("rule", "Section rule", x, y, w, 0.7, color=color)

    def cover_editorial(self):
        m, s, c = self.margin, self.split, self.c
        self.section(m, 35, 93, INK)
        self.text(
            "Date",
            m + 104,
            36,
            s - m - 134,
            f"{self.deck['organization']}    {self.deck['asOf']}",
            11,
            GRAY,
            align="right",
        )
        self.title_box(m - 3, 148, s - m - 34, 63, lines=2)
        self.text("Subtitle", m, 328, s - m - 56, c["subtitle"], 18, SLATE, lines=2)
        self.text("Scope", m, 419, s - m - 97, c["stamp"], 16, RED, True)
        self.credits(folio=s - 161)

    def exec_summary_kpi(self):
        m, s, c = self.margin, self.split, self.c
        self.section(m, 35, 140, LIGHT)
        self.title_box(m, 74, s - 2 * m + 4, 36, WHITE, 2)
        hero, *rows = c["metrics"]
        self.text("Value", m - 3, 206, s - 2 * m + 16, hero["value"], 76, WHITE, True)
        self.text(
            "Measure",
            m,
            311,
            s - 2 * m,
            hero["label"] + "（" + hero["unit"] + "）",
            17,
            LIGHT,
        )
        self.text("Delta", m, 380, s - 2 * m, hero["delta"], 28, WHITE, True)
        x, w = s + m + 5, W - s - 2 * m - 5
        self.text("Period", x, 35, w, c["period"], 13, GRAY, True)
        for i, entry in enumerate(rows):
            dy = 306 / len(rows)
            y = 65 + dy * i
            self.rule(y, x, w)
            label = entry["label"] + (
                "（" + entry["unit"] + "）" if entry["unit"] else ""
            )
            self.text(
                "Value",
                x - 2,
                y + dy / 2 - 34,
                267,
                entry["value"],
                51,
                RED if i == len(rows) - 1 else INK,
                True,
            )
            self.rich(
                "Measure",
                x + 281,
                y + dy / 2 - 25,
                w - 281,
                [[Run(label, 16, INK, True)], [Run(entry["delta"], 15, GRAY)]],
                25,
            )
        self.rule(371, x, w)
        self.text("Thesis", x, 394, w, c["thesis"], 17, lead=26, lines=3)
        self.credits(x=x, right=W - 24, folio=s - 64 - m, dark_number=True)

    def chart_insight(self):
        m, c = self.margin, self.c
        percent = re.search(r"[-+]?\d+(?:[.]\d+)?%$", self.title)
        self.title_box(m, 31, 750, 40, accent=percent.group() if percent else None)
        self.section(802, 55, W - m - 802, align="right")
        self.text("Measure", m, 132, 490, c["chart"]["label"], 17, SLATE, True)
        self.chart(m - 8, 169, 559, 273, c["chart"])
        for i, (key, value) in enumerate(c["points"]):
            y = 123 + 119 * i
            self.text("Change", 651, y, 269, key, 26, RED if i == 2 else INK, True)
            self.text("Insight", 651, y + 42, 268, value, 16, SLATE, lead=22, lines=3)
        self.credits()

    def dual_chart_compare(self):
        m, s, c = self.margin, self.split, self.c
        self.title_box(m, 53, s - m * 2, 34)
        self.text(
            "Counterpoint",
            s + m,
            53,
            W - s - m * 2,
            c.get("countertitle", c["charts"][1]["series"][0]["name"]),
            34,
            bold=True,
        )
        for i, chart in enumerate(c["charts"]):
            x = [m, s + m][i]
            w = [s, W - s][i] - 2 * m
            self.text("Measure", x, 119, w, chart["label"], 14, GRAY, True)
            self.chart(x - 5, 157, w + 10, 245, chart)
        self.text(
            "Remainder", m, 429, s - 2 * m, self.slide["section"], 15, SLATE, True
        )
        self.text(
            "Implication",
            s + m,
            429,
            W - s - 2 * m,
            c["insight"],
            15,
            SLATE,
            True,
            lines=2,
        )
        self.credits()

    def competitor_matrix(self):
        m, c = self.margin, self.c
        self.title_box(m, 27, 762, 36)
        self.section(813, 47, W - m - 813, align="right")
        self.text("Pricing basis", m, 91, W - 2 * m, c["caption"], 14, GRAY)
        self.table(m, 150, W - 2 * m, 253)
        self.text("Assumptions", m, 447, W - 2 * m, c["detail"], 13.5, SLATE, lines=2)
        self.credits()

    def architecture_flow(self):
        m, c = self.margin, self.c
        self.title_box(m, 32, 767, 36)
        self.section(818, 52, W - m - 818, align="right")
        for i, label in enumerate(c["columns"]):
            self.text("Stage", 55 + 315 * i, 146, 220, label, 14, GRAY, True, "center")
        for lane, (labels, tasks) in enumerate(zip(c["lanes"], c["tasks"])):
            for col, (label, task) in enumerate(zip(labels, tasks)):
                x, y = 55 + 315 * col, 181 + 102 * lane
                self.put(
                    "module",
                    label,
                    x,
                    y,
                    220,
                    75,
                    fill=None,
                    lead=26,
                    align="center",
                    rows=[
                        [Run(label, 18, RED if (lane, col) == (1, 1) else INK, True)],
                        [Run(task, 14, SLATE)],
                    ],
                )
                if col:
                    self.put("arrow", "Review flow", x - 95, y + 37.5, 95, 0)
        for i, (key, val) in enumerate(
            [(c["policy"], c["guard"]), (c["target"], c["measure"])]
        ):
            self.rich(
                "Control",
                m,
                420 + 34 * i,
                W - 2 * m,
                [[Run(key + "        ", 15, INK, True), Run(val, 15, SLATE)]],
                22,
            )
        self.credits()

    def case_study_photo(self):
        m, s, c = self.margin, self.split, self.c
        x, w = s + m + 5, W - s - 2 * m - 5
        self.section(x, 38)
        self.title_box(x, 72, w, 30)
        self.text("Effect", x - 6, 111, w + 6, c["value"], 108, RED, True, lead=127)
        self.text("Outcome", x, 246, w, c["metric"], 17, SLATE, True)
        for i, (key, val) in enumerate(c["points"]):
            y = 300 + 33 * i
            self.text("Label", x, y, 45, key, 14, INK, True)
            self.text("Evidence", x + 51, y, w - 51, val, 14, SLATE)
        self.rule(404, x, w)
        self.text("Limit", x, 424, w, c["limit"], 15, lines=2, lead=23)
        self.credits(x=x)

    def two_col_playbook(self):
        m, s, c = self.margin, self.split, self.c
        self.section(m, 45, 135, LIGHT)
        self.text("Workflow", m, 101, s - 2 * m, c["headings"][0], 37, WHITE, True)
        self.text(
            "Workflow", s + m, 45, W - s - 2 * m, c["headings"][1], 13, SLATE, True
        )
        self.title_box(s + m, 101, W - s - 2 * m, 37)
        for i, (action, before, after) in enumerate(c["rows"]):
            y = 180 + i * 86
            self.rule(y - 9, m, s - m * 2, "414750")
            self.rule(y - 9, s + m, W - s - 2 * m)
            self.text("Action", m, y + 7, 82, action, 15, WHITE, True)
            self.text(
                "Baseline",
                m + 95,
                y + 5,
                s - 2 * m - 95,
                before,
                15,
                LIGHT,
                lead=22,
                lines=3,
            )
            self.text(
                "Pilot", s + m, y + 5, W - s - 2 * m, after, 16, INK, lead=23, lines=3
            )
        self.text(
            "Decision rule",
            s + m,
            441,
            W - s - 2 * m,
            c["check"],
            13,
            RED,
            True,
            lead=19,
            lines=2,
        )
        self.credits(right=s - m, dark=True)

    def financial_table(self):
        m, s, c = self.margin, self.split, self.c
        self.title_box(m, 23, s - 2 * m, 34)
        self.text("Scope", m, 81, s - 2 * m, c["caption"], 14, GRAY)
        self.table(m, 114, s - 2 * m, 324, True)
        self.text("Qualification", m, 456, s - 2 * m, c["detail"], 12.5, GRAY, lines=2)
        x, w = s + m, W - s - 2 * m
        self.section(x, 40, w, LIGHT)
        self.text("ROI", x - 4, 104, w + 8, c["metric"], 78, WHITE, True)
        self.text("Definition", x, 209, w, c["label"], 15, LIGHT, True)
        self.text("Base case", x, 293, w, c["scenario"], 15, WHITE, lead=23, lines=4)
        self.text("Sensitivity", x, 399, w, c["downside"], 15, LIGHT, lead=23, lines=4)
        self.credits(right=s - m, dark_number=True)

    def step_framework(self):
        m, steps = self.margin, self.c["steps"]
        self.title_box(m, 27, 750, 37)
        self.section(801, 47, W - m - 801, align="right")
        for i, (title, task, trap) in enumerate(steps):
            x, y = m + 153 + 450 * (i % 2), 146 + 183 * (i // 2)
            if len(steps) == 3:
                x, y = m + 153, 105 + 126 * i
            w = 264 if len(steps) == 4 else W - x - m
            self.text("Action", x, y, w, title, 23, INK, True)
            self.text("Exercise", x, y + 39, w, task, 14.5, SLATE, lead=21, lines=3)
            self.text(
                "Caution",
                x,
                y + 109 if len(steps) == 4 else y + 86,
                w,
                trap,
                13,
                RED,
                True,
                lines=2,
            )
        self.credits()

    def roadmap_timeline(self):
        m, c = self.margin, self.c
        self.title_box(m, 29, 706, 38)
        self.section(754, 50, W - m - 754, align="right")
        self.text("Outcomes", 675, 118, 245, c["milestone"], 14, GRAY, True)
        for j in range(4):
            self.text(
                "Quarter", 180 + 117 * j, 113, 117, f"Q{j + 1}", 18, INK, True, "center"
            )
        for key, x, w in [("label", m, 125), ("deliver", 675, W - m - 675)]:
            self.put(
                "column",
                key,
                x,
                166,
                w,
                248,
                size=15 if key == "label" else 14,
                bold=key == "label",
                labels=[p[key] for p in c["phases"]],
            )
        for j, p in enumerate(c["phases"]):
            self.put(
                "phase",
                p["label"],
                183 + 117 * (p["start"] - 1),
                180 + 62 * j,
                (p["end"] - p["start"] + 1) * 117 - 6,
                34,
                align="center",
                lead=20,
                rows=[[Run(p["work"], 13, WHITE, True)]],
                fill=SLATE if j else RED,
            )
        self.text("Gate", m, 445, W - 2 * m, c["gate"], 14.5, SLATE, lines=2)
        self.credits()

    def closing_cta(self):
        m, s, c = self.margin, self.split, self.c
        w = s - 2 * m - 34
        self.section(m, 36)
        self.title_box(m, 129, w, 39)
        self.text("Request", m - 4, 180, 284, c["ask"], 78, RED, True)
        self.text("Request label", m + 290, 237, w - 290, c["unit"], 15, SLATE, True)
        for i, (option, detail) in enumerate(c["options"]):
            y = 300 + i * 61
            self.text("Choice", m, y, 88, option, 17, INK, True)
            self.text("Terms", m + 98, y, w - 98, detail, 15, SLATE, lead=22, lines=2)
        self.rule(421, m, w)
        self.text(
            "Next decision", m, 437, w, c["next"], 15.5, bold=True, lead=22, lines=2
        )
        self.credits(folio=m + w - 64)


def pages(deck, folder):
    return [Page(deck, slide, i, folder) for i, slide in enumerate(deck["slides"], 1)]
