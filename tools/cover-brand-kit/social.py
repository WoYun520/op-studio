"""Four social compositions. Keep each panel usable as a standalone post."""

import math

from canvas import EN, ZH, Canvas, latin, measure, photo

WHITE = "#FFFFFF"
BLUE = "#0038FF"
INK = "#0B0F19"
DARK = "#0A0B0E"


def fit(text, maximum, width):
    family = EN if latin(text) else ZH
    return min(maximum, width * 1000 // measure(text, 1000, (family, 700)))


def poster(c, b, signature):
    sky = b["backdrop"]
    c.photo(
        sky,
        0,
        0,
        c.width,
        c.height,
        photo(sky),
    )
    title = b["headline"].splitlines()
    fs = min(fit(line, 408 if len(title) == 1 else 206, 1650) for line in title)
    for i, line in enumerate(title):
        c.text(
            f"title-{i}",
            line,
            990,
            312 - int(fs * len(title) * 0.52) + i * math.ceil(fs * 1.25),
            fs,
            b["ink"],
            True,
            "center",
            "headline",
        )
    slug = b["subject"]
    c.photo(
        slug,
        768,
        32,
        385,
        761,
        photo(slug),
    )
    if "subtitle" in b:
        c.text("subtitle", b["subtitle"], 115, 50, 28, b["ink"])
    if b.get("disclosure"):
        c.text("disclosure", b["disclosure"], 580, 50, 24, b["ink"])
    if signature:
        c.text("watermark", signature, 1860, 49, 26, "#334558", False, "right")


def swiss(c, b, signature):
    # Each crop bracket on the sides converges towards the square thumbnail.
    for i in range(6):
        inset = 68 * i
        thick = 43
        for side in (0, 1):
            x = 42 + inset if side == 0 else 1758 - inset - thick
            top = inset if side == 0 else 0
            c.rect(f"spine-{side}-{i}", x, top, thick, 766 - inset, BLUE)
            c.rect(
                f"return-{side}-{i}",
                0 if side == 0 else x,
                inset if side == 0 else 766 - inset - thick,
                42 + inset + thick,
                thick,
                BLUE,
            )
    lines = b["headline"].splitlines()
    fs = min(fit(line, 153, 680) for line in lines)
    for i, line in enumerate(lines):
        c.text(
            f"title-{i}",
            line,
            900,
            143 + 197 * i + (153 - fs) // 2 + (98 if len(lines) == 1 else 0),
            fs,
            INK if i == 0 else BLUE,
            True,
            "center",
            "headline",
        )
    c.text("subtitle", b["subtitle"], 900, 580, 35, INK, True, "center")
    # Preserve a single centered line across different text shapers.
    c.layers[-1].update(x=580, width=640, textAlign="center")
    if b.get("disclosure"):
        c.text("disclosure", b["disclosure"], 900, 665, 24, INK, False, "center")
    if signature:
        c.text("watermark", signature, 490, 46, 24, INK)


def card_title(c, text, x, top, sizes, width, color):
    lines = text.splitlines()
    for i, line in enumerate(lines):
        size = fit(line, sizes[i], width)
        c.text(f"title-{i}", line, x, top, size, color, True, role="headline")
        top += math.ceil(1.25 * size)


COSTS = ("#E7B29A", "#BFCDD6", "#CDBDAE")


def cup_counts(b):
    """Assign each whole cup to the expense it starts paying down."""
    price, cost, fixed = b["price"], b["variable"], b["fixed"]
    if not all(type(v) is int and v > 0 for v in (price, cost, fixed)) or price <= cost:
        raise ValueError("Expected positive whole yuan and price above unit cost")
    margin = price - cost
    paid, remainder = divmod(fixed, margin)
    if not 3 <= paid <= 100:
        raise ValueError("The ten-column matrix fits 3 to 100 full cost cups")
    parts = b["expenses"]
    if len(parts) != 3 or any(type(v) is not int or v <= 0 for _, v in parts):
        raise ValueError("Expected three positive whole-yuan expenses")
    if sum(value for _, value in parts) != fixed:
        raise ValueError("The expenses must add up to the daily fixed cost")
    total = 0
    stops = []
    for _, value in parts:
        total += value
        stops.append(min(paid, (total + margin - 1) // margin))
    if not 0 < stops[0] < stops[1] < stops[2]:
        raise ValueError("Each cost group must occupy a cup")
    return {
        "contribution": margin,
        "costEnds": stops,
        "firstProfitableCup": paid + 1,
        "firstProfit": margin - remainder,
        "cupsShown": paid + 10,
    }


def cup(c, index, x, y, height, tone):
    # A flat lid, a sliver of paper and a tapered body form one takeaway cup.
    left = x + (94 - min(94, height + 6)) // 2
    right = 2 * x + 94 - left
    cap = height // 10
    inset = height // 9
    key = f"cup-{index:02}"
    c.rect(key + "-lid", left, y, right - left, cap, tone)
    top = y + cap + 4
    c.polygon(
        key,
        [
            (left + 3, top),
            (right - 3, top),
            (right - inset, y + height),
            (left + inset, y + height),
        ],
        tone,
    )
    size = min(28, max(18, height // 3))
    c.text(
        key + "-number",
        f"{index:02}",
        x + 47,
        (top + y + height) // 2 - round(size * 0.62),
        size,
        WHITE if tone == BLUE else "#35332F",
        tone == BLUE,
        "center",
    )


def economics(c, b, signature):
    ink, gray = "#191917", "#565652"
    price, cost, fixed = b["price"], b["variable"], b["fixed"]
    values = cup_counts(b)
    stops = values["costEnds"]
    margin = values["contribution"]
    paid = stops[-1]
    first = values["firstProfitableCup"]
    profit = values["firstProfit"]
    title = b["headline"]
    card_title(c, title, 70, 84, (50, 50) if "\n" in title else (75,), 1060, ink)
    specs = f"每杯 ¥{price} · 原料 ¥{cost} · 贡献 ¥{margin} · 日固定开支 ¥{fixed}"
    c.text("unit-economics", specs, 75, 216, 34, ink)
    for i, ((label, value), x) in enumerate(
        zip(b["expenses"], [77, 415, 770], strict=True)
    ):
        c.rect(f"key-{i}", x, 342, 26, 26, COSTS[i])
        c.text(f"expense-{i}", f"{label}  ¥{value:,}", x + 42, 337, 28, ink)

    # Reserve the last line for the first ten profitable sales. Keep the
    # baseline and pointer fixed when editing a non-integral break-even point.
    rows = math.ceil(paid / 10)
    pitch = min(115, 575 // rows)
    height = min(98, pitch - 9)
    for i in range(paid):
        group = next(j for j, end in enumerate(stops) if i < end)
        cup(
            c,
            i + 1,
            76 + i % 10 * 106,
            990 - (rows - i // 10) * pitch,
            height,
            COSTS[group],
        )
    for i in range(10):
        cup(c, first + i, 76 + i * 106, 1082, height, BLUE)

    for i, x in enumerate((76, 863)):
        c.rect(f"bracket-{i}", x, 1020, 260, 2, gray)
        c.rect(f"return-{i}", x if not i else x + 258, 1000, 2, 20, gray)
    c.text(
        "allocated",
        f"前 {paid} 杯都在替固定开支打工",
        600,
        997,
        35,
        ink,
        False,
        "center",
    )
    c.rect("leader", 122, 1096 + height, 3, 1263 - 1096 - height, BLUE)
    c.rect("leader-end", 122, 1260, 54, 3, BLUE)
    message = (
        f"从第 {first} 杯起，每杯净赚 ¥{margin}"
        if profit == margin
        else f"第 {first} 杯净赚 ¥{profit}，之后每杯 ¥{margin}"
    )
    c.text("profit", message, 201, 1222, fit(message, 62, 915), BLUE, True)
    c.rect("footer-rule", 76, 1395, 1048, 1, "#918F88")
    divisor = f"(¥{price} - ¥{cost})" if profit == margin else f"¥{margin}"
    formula = f"¥{fixed:,} ÷ {divisor}"
    result = f"= {paid} 杯" if profit == margin else f"≈ {fixed / margin:.2f} 杯"
    c.text("equation", f"盈亏平衡点    {formula} {result}", 75, 1426, 29, ink)
    c.text("disclosure", b["disclosure"], 75, 1483, 24, gray)
    if signature:
        c.text("watermark", signature, 1123, 1481, 25, gray, False, "right")


STAGE = (98, 255, 800, 710)


def proof_panel(c, url, word, slug):
    x, y, width, height = STAGE
    c.rect("frame", x - 1, y - 1, width + 2, height + 2, "#42444A")
    c.photo(slug, x, y, width, height, url)
    c.layers[-1]["name"] = "01 实拍底图"
    c.rect("exposure", x, y, width, height, DARK)
    c.layers[-1]["fill"] = [
        {
            "type": "linear_gradient",
            "angle": 0,
            "stops": [
                {"offset": p, "color": DARK + a}
                for p, a in ((0, "ED"), (0.25, "9A"), (0.56, "20"), (1, "70"))
            ],
        }
    ]
    c.text("corner", "AF-C", x + 695, y + 625, 22, WHITE, role="02 辅助角标")
    c.text("change", word, x + 55, y + 475, 122, WHITE, True, role="03 活字")
    c.rect("focus", x + 58, y + 626, 239, 1, "#D5E3FC")


def comparison(c, b, signature):
    muted, pale = "#898D96", "#B5B8C0"
    card_title(c, b["headline"], 94, 98, (64, 52), 1340, "#F2F3F5")
    slug = b["photo"]
    url = photo(slug)
    proof_panel(c, url, b["after"], slug)
    c.text("stack", "图层改动", 983, 317, 24, pale)
    previous = None
    for i, (name, y) in enumerate(
        [("实拍底图", 416), ("辅助角标", 504), ("主标题文字", 592), ("画板裁切", 796)],
        1,
    ):
        active = i == 3
        color = WHITE if active else muted
        if previous:
            c.rect(f"link-{i}", 994, previous + 35, 1, y - previous - 36, "#303238")
        previous = y
        c.rect(
            f"node-{i}",
            989,
            y + 12,
            11,
            11,
            "#6DABFF" if active else "#474B52",
            kind="ellipse",
        )
        c.text(f"number-{i}", f"{i:02}", 1030, y + 2, 26, color)
        c.text(f"entry-{i}", name, 1099, y, 30, color, active)
        if not active:
            c.text(f"status-{i}", "未改动", 1498, y + 3, 25, muted, align="right")
    c.text("diff", f"「{b['before']}」→「{b['after']}」", 1082, 651, 36, WHITE, True)
    c.text("proof", "底图变化 0 px", 1101, 722, 25, pale)
    c.text("flat", "扁平 PNG 合并为单层", 97, 1062, 27, pale)
    c.text("live", "·   OpenPencil .op 仅改文字层", 386, 1062, 27, pale)
    if signature:
        c.text("watermark", signature, 1500, 1064, 24, muted, False, "right")


def create(row, brief, signature):
    kind = row["canvas"]
    c = Canvas(
        row["id"],
        row["size"],
        {"card-4x3": DARK, "card-3x4": "#FAF9F6"}.get(kind, WHITE),
    )
    if kind == "wechat-banner-235x1":
        swiss(c, brief, signature)
    elif kind == "card-3x4":
        economics(c, brief, signature)
    else:
        {"x-cover-5x2": poster, "card-4x3": comparison}[kind](c, brief, signature)
    return c.doc()
