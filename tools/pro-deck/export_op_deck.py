"""Export a 1.1 document. Preserve native text and geometry."""

import json
from base64 import b64encode

from fonts import CJK, FONT
from layout import GRAY, INK, PALE, PAPER, RULE, SERIES, WHITE, H, Run, W
from native_evidence import cell_style, chart_color, measure_tab, scale
from validate_deck import series_values

S = 3


def fill(color):
    return [{"type": "solid", "color": "#" + color}]


def number(v, fmt):
    digits = len(fmt.split(".")[1].strip("%")) if "." in fmt else 0
    return f"{v:.{digits}%}" if "%" in fmt else f"{v:.{digits}f}"


class Board:
    def __init__(self, page):
        self.kids = []
        i = page.number - 1
        self.id = f"artboard-{i + 1:02}"
        self.node = {
            "type": "frame",
            "id": self.id,
            "name": f"{i + 1:02}  {page.title}",
            "x": (i % 3) * (W + 60) * S,
            "y": (i // 3) * (H + 100) * S,
            "layout": "none",
            "width": W * S,
            "height": H * S,
            "fill": fill(getattr(page, "background", WHITE)),
            "children": self.kids,
        }
        if getattr(page, "editorial_ink", False):
            self.node["role"] = "editorial-ink"
        if page.plate is not None:
            uri = "data:image/png;base64," + b64encode(page.plate.read_bytes()).decode()
            self.add(
                "rectangle",
                page.plate.stem,
                0,
                0,
                W,
                H,
                locked=True,
                fill=[{"type": "image", "url": uri, "mode": "fill"}],
            )
        for e in page.items:
            d = e.data
            box = (e.x, e.y, e.w, e.h)
            if e.kind == "table":
                self.table(e)
            elif e.kind == "chart":
                self.chart(e)
            elif e.kind == "column":
                # Keep row leading below four em for the native layout engine.
                size = max(d["size"], e.h / len(d["labels"]) / 3.8)
                rows = [[Run(s, size, INK, d["bold"])] for s in d["labels"]]
                self.text(e.name, *box, rows, e.h / len(rows))
            elif e.kind in ("rule", "ellipse", "rectangle"):
                self.add(
                    "ellipse" if e.kind == "ellipse" else "rectangle",
                    e.name,
                    *box,
                    fill=fill(d["color"]),
                )
            elif e.kind == "arrow":
                self.add(
                    "rectangle", e.name, e.x, e.y - 0.7, e.w - 7, 1.4, fill=fill(GRAY)
                )
                self.add(
                    "path",
                    "Arrow head",
                    e.x + e.w - 8,
                    e.y - 4,
                    8,
                    8,
                    d="M0 0 L24 12 L0 24 Z",
                    fill=fill(GRAY),
                )
            else:
                if e.kind in ("module", "phase") and d["fill"]:
                    self.add(
                        "rectangle",
                        e.name,
                        *box,
                        fill=fill(d["fill"]),
                        cornerRadius=4 * S if e.kind == "module" else 0,
                    )
                # Give each block a tight box so its baseline stays centered in both renderers.
                height = d["lead"] * len(d["rows"])
                y = d.get("board_y", e.y + (e.h - height) / 2)
                self.text(e.name, e.x, y, e.w, height, d["rows"], d["lead"], d["align"])

        # The .op layer stack is front-to-back, unlike the PowerPoint creation order.
        self.kids.reverse()

    def add(self, kind, name, x, y, w, h, **kwargs):
        self.kids.append(
            dict(
                type=kind,
                id=f"{self.id}-{len(self.kids) + 1}",
                name=name,
                x=x * S,
                y=y * S,
                width=w * S,
                height=h * S,
                **kwargs,
            )
        )

    def text(self, name, x, y, w, h, rows, lead, align="left"):
        # In sparse tables and charts a row can be taller than the supported line-height.
        # Center its label independently instead of letting the editor collapse the rows.
        if len(rows) > 1 and lead > 4 * rows[0][0].size:
            for i, row in enumerate(rows):
                self.text(
                    name, x, y + i * lead, w, lead, [row], 1.3 * row[0].size, align
                )
            return
        runs = []
        for i, row in enumerate(rows):
            for j, r in enumerate(row):
                light = r.family == "Helvetica Neue Light"
                family = (FONT if light else r.family) if r.text.isascii() else CJK
                runs.append(
                    {
                        "text": ("\n" if i and not j else "") + r.text,
                        "fontFamily": family,
                        "fontSize": r.size * S,
                        "fill": "#" + r.color,
                        "fontWeight": 700 if r.bold else 300 if light else 400,
                    }
                )
        # Use a single editable text layer for a column and style each paragraph.
        first = runs[0]
        content = first["text"] if len(runs) == 1 else runs
        self.add(
            "text",
            name,
            x,
            y,
            w,
            h,
            content=content,
            fontSize=first["fontSize"],
            fontFamily=first["fontFamily"],
            fontWeight=first["fontWeight"],
            fill=fill(rows[0][0].color),
            textAlign=align,
            lineHeight=lead * S / first["fontSize"],
            textAlignVertical="middle",
            textGrowth="fixed-width-height",
        )

    def table(self, e):
        t = e.data["table"]
        rows, widths = t["rows"], t["widths"]
        rh, x = e.h / len(rows), e.x
        for j, weight in enumerate(widths):
            w = weight * e.w
            padding = t.get("padding", 18 if t.get("focus") == j else 11)
            if t.get("focus") != j and "focusCell" not in t:
                self.add("rectangle", "Header", x, e.y, w, rh, fill=fill(PAPER))
            lines, data = [], []
            for i, row in enumerate(rows):
                _, color, bold, align = cell_style(e, i, j)
                label, _, units = row[j].partition("\t")
                lines.append([Run(label, e.data["size"], color, bold)])
                data.append([Run(units, e.data["size"], color, bold)])
            column = w - 2 * padding
            if any(row[0].text for row in data):
                stop = measure_tab(w)
                self.text(
                    "Quantity and rate",
                    x + padding + stop,
                    e.y,
                    column - stop,
                    e.h,
                    data,
                    rh,
                )
                column = stop
            self.text(
                rows[0][j].split("\t")[0],
                x + padding,
                e.y,
                column,
                e.h,
                lines,
                rh,
                align,
            )
            x += w
        for i in range(1, len(rows)):
            self.add(
                "rectangle",
                "Row rule",
                e.x,
                e.y + i * rh,
                e.w,
                0.6,
                fill=fill(t.get("rule", RULE)),
            )

    def chart(self, e):
        spec = e.data["chart"]
        cats = spec["categories"]
        data = [series_values(spec, s) for s in spec["series"]]
        count = len(data)
        lo, hi = scale(spec)
        if "focusPoint" in spec:
            # Mirror PowerPoint's outside-end labels, category axis and plot margins.
            pitch = (e.w - 22) / len(cats)
            bar = pitch / (1 + spec["gap"] / 100)
            baseline = e.y + e.h - 35
            for i, value in enumerate(data[0]):
                x = e.x + 11 + pitch * i
                h = (e.h - 46) * value / hi
                y = baseline - h
                self.add(
                    "rectangle",
                    f"Month {i}",
                    x + (pitch - bar) / 2,
                    y,
                    bar,
                    h,
                    fill=fill(chart_color(spec, 0, i)),
                )
                label = [[Run(str(value), 15, spec["labels"], True)]]
                self.text(f"Value {i}", x, y - 24, pitch, 20, label, 20, "center")
            # Keep the axis editable as one row. Pad months so crossing October
            # or New Year cannot change the spacing between column centers.
            months = ("\u3000" * 3).join(f"{int(cat.split()[0]):02}月" for cat in cats)
            # Hiragino Sans GB W3 uses 0.657 em per digit, one em per CJK character.
            axis = [[Run(months, pitch / (4 + 2 * 0.657), spec["axis"])]]
            self.text(
                "Periods", e.x + 11, baseline + 8, e.w - 22, 22, axis, 22, "center"
            )
            return
        if spec["kind"] == "bar":
            rh = e.h / len(cats)
            self.text(
                "Categories",
                e.x,
                e.y,
                78,
                e.h,
                [[Run(c, 13, GRAY)] for c in cats],
                rh,
                "right",
            )
            x, w = e.x + 87, e.w - 145
            for j, values in enumerate(data):
                step = 0.68 * rh / count
                for i, v in enumerate(values):
                    y = e.y + rh * (i + 0.16) + j * step
                    self.add(
                        "rectangle",
                        cats[i],
                        x + w * (min(0, v) - lo) / (hi - lo),
                        y,
                        abs(v) / (hi - lo) * w,
                        step,
                        fill=fill(chart_color(spec, j, i)),
                    )
                labels = [
                    [Run(number(v, spec["format"]), 15, INK, True)] for v in values
                ]
                self.text(
                    "Values",
                    x + w + 1,
                    e.y + (j - (count - 1) / 2) * step,
                    54,
                    e.h,
                    labels,
                    rh,
                    "right",
                )
            return
        x, y = e.x + 65, e.y
        w, h = e.w - 65, e.h - (count + 1) * 21 - 10
        pitch = w / len(cats)
        step = pitch * 0.62 / count
        self.add(
            "rectangle", "Axis", x, y + h * hi / (hi - lo), w, 0.75, fill=fill(PALE)
        )
        for j, values in enumerate(data):
            points = []
            for i, v in enumerate(values):
                cx = x + pitch * (i + 0.5)
                cy = y + h * (hi - v) / (hi - lo)
                if spec["kind"] == "column":
                    self.add(
                        "rectangle",
                        cats[i],
                        cx + (j - count / 2) * step,
                        min(cy, y + h * hi / (hi - lo)),
                        step,
                        abs(v) * h / (hi - lo),
                        fill=fill(chart_color(spec, j, i)),
                    )
                else:
                    points.append((cx, cy))
                    self.add(
                        "ellipse", cats[i], cx - 4, cy - 4, 8, 8, fill=fill(SERIES[j])
                    )
            if points:
                left, top = points[0][0], min(p[1] for p in points)
                height = max(1, max(p[1] for p in points) - top)
                path = "M" + " L".join(
                    f"{(px - left) * S} {(py - top) * S}" for px, py in points
                )
                self.add(
                    "path",
                    spec["series"][j]["name"],
                    left,
                    top,
                    points[-1][0] - left,
                    height,
                    fill=[],
                    d=path,
                    stroke={
                        "thickness": (3.25 if j == 0 else 2.75) * S,
                        "fill": fill(SERIES[j]),
                    },
                )
        # A shared axis and data labels below the line also keep close series legible.
        for i, label in enumerate([""] + cats):
            lines = [[Run(label, 12, GRAY)]]
            for j, series in enumerate(spec["series"]):
                word = number(data[j][i - 1], spec["format"]) if i else series["name"]
                lines.append([Run(word, 13, SERIES[j], True)])
            self.text(
                "Series" if not i else label,
                x + (i - 1) * pitch if i else e.x,
                y + h + 8,
                pitch if i else 65,
                21 * len(lines),
                lines,
                21,
                "center",
            )


def export(pages, path):
    boards = [Board(page).node for page in pages]
    doc = {
        "version": "1.1",
        "children": [],
        "pages": [
            {"id": "presentation", "name": pages[0].deck["name"], "children": boards}
        ],
    }
    path.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), "utf-8")
