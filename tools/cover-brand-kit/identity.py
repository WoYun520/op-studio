"""One-page identity inventory. The 45 degree fold in the F repeats across the pattern."""

import re
from itertools import pairwise

from PIL import ImageColor

from canvas import EN, FONTS, ZH
from preflight import luminance

GRAY = "#535350"
RULE = "#A29F99"
PAPER = "#F8F7F4"


def ratio(a, b):
    low, high = sorted(luminance(ImageColor.getrgb(v)) for v in (a, b))
    return (high + 0.05) / (low + 0.05)


def mark(c, key, x, y, scale, ink):
    # Parallel creases make the top and cross-stroke of an open F.
    # Split at the miter instead of painting a counter in the paper colour.
    for i, path in enumerate(
        (
            [(0, 50), (0, 16), (16, 0), (48, 0), (38, 4), (18, 4), (4, 18), (4, 46)],
            [
                (38, 4),
                (38, 0),
                (48, 0),
                (30, 18),
                (18, 18),
                (4, 32),
                (4, 26),
                (16, 14),
                (28, 14),
            ],
            [
                (0, 44),
                (14, 30),
                (26, 30),
                (40, 16),
                (46, 16),
                (28, 34),
                (16, 34),
                (0, 50),
            ],
        )
    ):
        c.polygon(f"{key}-{i}", [(x + a * scale, y + b * scale) for a, b in path], ink)


def lockups(c, b, ink):
    c.text("name", b["name"], 99, 54, 21, ink, True)
    c.text("headline", b["headline"], 204, 54, 21, ink)
    c.text("disclosure", b["disclosure"], 1819, 54, 19, GRAY, align="right")
    c.rect("begin", 100, 97, 1720, 1, RULE)
    for i, (x, label) in enumerate(
        [
            (100, "图形标志"),
            (353, "主字标"),
            (1196, "横式组合"),
            (1470, "竖式组合"),
            (1651, "单色反白"),
        ]
    ):
        c.text(f"lockup-{i}", label, x, 121, 18, GRAY)
    mark(c, "fold", 111, 179, 3, ink)
    c.text("brand-name", b["name"], 345, 197, 104, ink, True)
    c.text("wordmark", b["wordmark"], 799, 187, 118, ink, True)
    mark(c, "horizontal", 1197, 227, 1, ink)
    c.text("horizontal-word", b["wordmark"], 1261, 220, 52, ink, True)
    mark(c, "vertical", 1487, 204, 1, ink)
    c.text("vertical-name", b["name"], 1511, 273, 24, ink, True, "center")
    c.rect("reverse", 1651, 187, 169, 135, ink)
    mark(c, "negative", 1712, 229, 1, PAPER)
    c.rect("end-lockups", 100, 377, 1720, 1, RULE)


def creases(c, ink):
    # Join the same diagonal and landing in alternating directions. Offset
    # each set of three lines like the three strokes in the folded letter.
    for row in range(6):
        for line in range(3):
            y = 459 + 34 * row + line * 7
            points = [(1196, y + 20)]
            for i in range(8):
                x = 1196 + 78 * i
                points.extend(
                    [(x + 20, y), (x + 39, y), (x + 59, y + 20), (x + 78, y + 20)]
                )
            path = points + [(x, y + 3) for x, y in reversed(points)]
            c.polygon(f"crease-{row}-{line}", path, ink)


def palette(c, swatches, ink):
    c.text("colors", "标准色", 100, 402, 18, GRAY)
    c.text("pattern", "连续折纹", 1196, 402, 18, GRAY)
    for i, (name, tone) in enumerate(swatches):
        x = 100 + 363 * i
        sample = PAPER if i == 0 else ink
        if ratio(tone, sample) < 4.5:
            raise ValueError(f"Insufficient brand contrast for {name}")
        if i == 2:
            c.rect("keyline", x - 1, 458, 324, 209, RULE)
        c.rect(f"swatch-{i}", x, 459, 322, 207, tone)
        c.text(f"role-{i}", name, x + 18, 478, 21, sample, True)
        c.text(f"hex-{i}", tone, x + 18, 513, 20, sample)
        rgb = "  ".join(str(v) for v in ImageColor.getrgb(tone))
        c.text(f"rgb-{i}", "RGB   " + rgb, x + 18, 544, 19, sample)
    creases(c, ink)
    c.rect("end-swatches", 100, 715, 1720, 1, RULE)


def pictograms(c, ink):
    # Geometry from a floor plan, a projecting sign, a plinth and folded sheets.
    icons = {
        "空间": [
            [(0, 24), (0, 0), (72, 0), (72, 72), (0, 72), (0, 50)],
            [(36, 0), (36, 28)],
            [(72, 44), (45, 44), (45, 72)],
            [(0, 24), (21, 45)],
        ],
        "导视": [
            [(16, 0), (16, 72)],
            [(4, 72), (28, 72)],
            [(0, 10), (56, 10), (72, 26), (56, 42), (0, 42), (0, 10)],
            [(32, 26), (52, 26)],
        ],
        "展陈": [
            [(0, 72), (72, 72)],
            [(7, 72), (7, 42), (65, 42), (65, 72)],
            [(14, 0), (58, 0), (58, 29), (14, 29), (14, 0)],
            [(29, 0), (29, 29)],
            [(43, 0), (43, 29)],
        ],
        "印刷": [
            [(6, 62), (6, 0), (45, 0), (64, 19), (64, 62), (6, 62)],
            [(45, 0), (45, 19), (64, 19)],
            [(17, 33), (52, 33)],
            [(17, 45), (41, 45)],
            [(15, 72), (73, 72), (73, 26)],
        ],
    }
    c.text("icons", "空间图标", 100, 746, 18, GRAY)
    for i, (name, lines) in enumerate(icons.items()):
        x, y = 108 + i * 121, 839
        for j, path in enumerate(lines):
            for k, ((a, b), (u, v)) in enumerate(pairwise(path)):
                key = f"icon-{i}-{j}-{k}"
                if a == u or b == v:
                    c.rect(
                        key,
                        x + min(a, u) - 2,
                        y + min(b, v) - 2,
                        abs(u - a) + 4,
                        abs(v - b) + 4,
                        ink,
                    )
                else:
                    c.polygon(
                        key,
                        [
                            (x + a - 3, y + b),
                            (x + u - 3, y + v),
                            (x + u + 3, y + v),
                            (x + a + 3, y + b),
                        ],
                        ink,
                    )
        c.text(f"icon-caption-{i}", name, x + 36, 954, 22, ink, False, "center")


def typography(c, b, ink):
    for i, (x, usage, weight, style) in enumerate(
        [(609, "标题", "700", "Bold"), (1265, "正文", "400", "Regular")]
    ):
        bold = i == 0
        c.text(f"role-zh-{i}", f"{usage}    {FONTS[ZH][1]}  {weight}", x, 746, 18, GRAY)
        c.text(f"role-en-{i}", f"{FONTS[EN][1]}  {style}", x + 300, 747, 18, GRAY)
        c.text(
            f"sample-zh-{i}",
            f"{b['name']}  {b['headline']}",
            x - 2,
            799,
            38 if bold else 34,
            ink,
            bold,
        )
        for j, line in enumerate(
            [
                "Aa Bb Cc Dd Ee Ff Gg Hh Ii Jj Kk Ll Mm",
                "Nn Oo Pp Qq Rr Ss Tt Uu Vv Ww Xx Yy Zz",
                "01 23 45 67 89",
            ]
        ):
            c.text(
                f"sample-en-{i}-{j}",
                line,
                x,
                870 + j * 43,
                28 if bold else 27,
                ink,
                bold,
            )
    c.rect("end", 100, 1024, 1720, 1, RULE)


def manual(c, b):
    swatches = b["colors"]
    if len(swatches) != 3 or not all(
        re.fullmatch("#[0-9a-fA-F]{6}", color) for _, color in swatches
    ):
        raise ValueError("Expected three six-digit brand colors")
    ink = swatches[0][1]
    lockups(c, b, ink)
    palette(c, swatches, ink)
    pictograms(c, ink)
    typography(c, b, ink)
