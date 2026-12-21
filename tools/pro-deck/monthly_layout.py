"""Editable print layouts shared by PowerPoint and OpenPencil, in 960 x 540 points."""

from math import sqrt

from layout import FONT, Page, Run, width
from print_looks import LOOKS, measure
from validate_deck import require

PLANS = ("企业版", "团队版", "入门版")
SOURCES = ("伙伴推荐", "内容营销", "付费广告")
MARGIN, SPAN = 34, 892


def month(period):
    return f"{int(period[-2:])} 月"


def pct(value):
    return value.removesuffix(".0") + "%"


def signed(value):
    return format(value, "+,") if value else "0"


class MonthlyPage(Page):
    def __init__(self, deck, n, focus, title, source, cue):
        self.deck, self.number, self.plate, self.items = deck, n, None, []
        self.slide = {"title": title, "notes": cue, "refs": ["ledger"]}
        self.title = title
        self.look = a = LOOKS[deck["look"]]
        self.background = a.ground(n)
        self.editorial_ink = n in (1, 2, 4, 7, 8)
        deck["slides"].append(self.slide)
        before, match, after = title.partition(focus)
        require(match and focus not in after, f"Ambiguous focus {title}")
        size = (39, 43, 44, 36, 35, 38, 37, 36)[n - 1]
        em = sum(0.55 if ch.isascii() else 1 for ch in title)
        while max(width(title, size, True), em * size) > SPAN - 5 and size > 22:
            size -= 1
        line = [
            Run(t, size, color, True)
            for t, color in [
                (before, a.text(n)),
                (match, a.focus(n)),
                (after, a.text(n)),
            ]
            if t
        ]
        self.rich("Title", MARGIN, 58 if n == 1 else 27, SPAN, [line], 1.3 * size)
        foot = ("FFFFFF" if n in (2, 7) else a.dim) if self.editorial_ink else a.muted
        self.text(
            "Source",
            MARGIN,
            504,
            839,
            f"来源　示例订阅平台模拟经营数据　{deck['asOf']}　/　{source}",
            11,
            foot,
        )
        self.text("Folio", 879, 502, 47, str(n), 13, foot, True, "right")

    def rect(self, name, x, y, w, h, color):
        if w > 0 and h > 0:
            self.put("rectangle", name, x, y, w, h, color=color)

    def dot(self, name, x, y, r, color):
        self.put("ellipse", name, x - r, y - r, 2 * r, 2 * r, color=color)

    def display(
        self,
        name,
        x,
        baseline,
        w,
        text,
        maximum,
        color,
        unit="",
        align="left",
        strong=False,
    ):
        # Use a baseline instead of vertically centering the font's large ascender box.
        # Keep Chinese units in their own native frame so both renderers share the baseline.
        face = self.look.face
        if strong:
            face = FONT
        bold = self.look.bold or strong
        advance = measure(text, face, bold)
        reserve = max(advance * 1.012, 0.52 * len(text), 1.01)
        ratio = (0.262 if self.number == 8 else 0.218) if unit else 0
        size = min(maximum, int((w - (7 if unit else 0)) / (reserve + ratio)))
        require(size >= 12, f"P{self.number} numeral too wide: {text}")
        ascent = {"Bodoni 72": 0.739}.get(face, 0.783)
        # The editor centers a full em instead of PowerPoint's text frame.
        # These native baseline fractions were measured from both renderers.
        board_ascent = {"Bodoni 72": 0.826}.get(face, 0.881 if bold else 0.875)
        box = w if not unit else w - size * ratio - 7
        run = Run(text, size, color, bold, face)
        self.put(
            "text",
            name,
            x,
            baseline - ascent * size,
            box,
            size,
            rows=[[run]],
            lead=size,
            align=align,
            board_y=baseline - board_ascent * size,
        )
        if unit:
            u = size * ratio
            self.text(
                name + " unit",
                x + size * advance + 6,
                baseline - u * 0.96,
                u + 1,
                unit,
                u,
                color,
                True,
            )


def headline(deck, f, prior, current):
    period = month(current["month"])
    p = MonthlyPage(
        deck,
        1,
        period,
        f"{period}订阅收入达 {current['revenue']:,} 万元",
        "订阅台账，按月确认收入，单位为万元",
        "先比较最近两个月的收入，再看续约和首购分别贡献了多少。",
    )
    a = p.look
    p.text(
        "Report",
        MARGIN,
        22,
        SPAN,
        f"示例订阅平台　/　{current['month'][:4]} 年经营月报",
        15,
        a.dim,
        True,
    )
    p.display(
        "Revenue total", 25, 441, 468, f"{current['revenue']:,}", 244, a.reverse, "万"
    )
    p.display(
        "Growth",
        32,
        207,
        225,
        ("+" if f["delta"] > 0 else "") + pct(f["growth"]),
        76,
        a.flare,
        strong=True,
    )
    word = "增加" if f["delta"] > 0 else "减少"
    change = f"{word} {abs(f['delta']):,} 万元" if f["delta"] else "持平"
    p.text("Change", 264, 188, 241, f"较 {month(prior['month'])}{change}", 19, a.dim)
    spec = {
        "kind": "column",
        "categories": [month(r["month"]) for r in f["history"]],
        "focusPoint": 5,
        "accent": a.flare,
        "peer": a.slate,
        "axis": a.dim,
        "axisLine": a.track,
        "labels": a.reverse,
        "gap": 20,
        "series": [
            {"name": "订阅收入（万元）", "values": [r["revenue"] for r in f["history"]]}
        ],
        "format": "0",
    }
    p.put(
        "chart",
        "Revenue",
        498,
        91,
        438,
        381,
        chart=spec,
        source=deck["sources"]["ledger"],
    )
    return p


def renewal(deck, f, prior, current):
    p = MonthlyPage(
        deck,
        2,
        "续约",
        f"续约贡献了 {pct(f['renewal_pct'])} 的订阅收入",
        "订阅台账，每点代表约 1% 的当月收入",
        "请客户成功团队核对即将到期的合同，区分首购和续约对收入的影响。",
    )
    a = p.look
    for i in range(100):
        p.dot(
            f"Dot {i}",
            578 + 37 * (i % 10),
            117 + 37 * (i // 10),
            15.4,
            a.reverse if i < f["dots"] else a.shade,
        )
    pp = float(f["renewal_pp"])
    change = f"提高 {pp:g}" if pp > 0 else f"下降 {-pp:g}"
    p.text(
        "Mix change",
        MARGIN,
        97,
        521,
        "占比与上月持平" if not pp else f"较上月{change} 个百分点",
        21,
        a.reverse,
    )
    p.display("Renewal share", 24, 387, 518, pct(f["renewal_pct"]), 266, a.reverse)
    p.text(
        "Sales mix",
        MARGIN,
        436,
        518,
        f"续约 {current['renewal']:,} 万元，首购 {current['new_revenue']:,} 万元",
        23,
        a.reverse,
        True,
    )
    return p


def allocation(deck, f, prior, current):
    top = PLANS[current["leader"]]
    circles = deck["tiers"] == "circles"
    p = MonthlyPage(
        deck,
        3,
        top,
        f"{top}占订阅收入的 {pct(f['tier_pct'])}",
        "订阅台账，面积按未舍入收入绘制，金额单位为万元",
        "各版本的收入均含续约和首购。每个版本只计一次，三者之和为当月订阅收入。",
    )
    a = p.look
    values, leader = current["tiers"], current["leader"]
    if circles:
        radii = [sqrt(value) for value in values]
        factor = min(167 / max(radii), (SPAN - 20) / (2 * sum(radii)))
        x = 480 - sum(radii) * factor - 10
    else:
        x = MARGIN
    for i, value in enumerate(values):
        color = a.tier_color(i, leader)
        fg = a.reverse if i == leader else a.ink
        if circles:
            r = radii[i] * factor
            p.dot(f"Area {i}", x + r, 282, r, color)
            p.display(
                f"Tier share {i}",
                x + r * 0.14,
                283 + r * 0.1,
                1.72 * r,
                pct(f["tier_shares"][i]),
                0.72 * r,
                fg,
                align="center",
            )
            p.text(
                f"Tier amount {i}",
                x,
                285 + r * 0.18,
                2 * r,
                f"{value:,} 万元",
                min(20, r * 0.21),
                fg,
                True,
                "center",
            )
            p.text(f"Tier {i}", x, 454, 2 * r, PLANS[i], 18, a.ink, True, "center")
            x += 2 * r + 10
        else:
            w = SPAN * value / current["revenue"]
            p.rect(f"Area {i}", x, 110, w, 317, color)
            size = min(
                190,
                int(
                    (w - 20)
                    / max(measure(pct(f["tier_shares"][i]), a.face, a.bold) * 1.03, 1.6)
                ),
            )
            p.display(
                f"Tier share {i}",
                x + 9,
                128 + size * 0.74,
                w - 20,
                pct(f["tier_shares"][i]),
                size,
                fg,
            )
            p.text(
                f"Tier amount {i}",
                x + 13,
                374,
                w - 18,
                f"{value:,} 万元",
                min(24, w / 6.5),
                fg,
                True,
            )
            p.text(f"Tier {i}", x, 441, w, PLANS[i], 20, a.ink, True)
            x += w
    return p


def costs(deck, f, prior, current):
    verb = "降至" if prior["blended"] > current["blended"] else "升至"
    trend = (
        f"从 {prior['blended']:,} 元{verb}"
        if prior["blended"] != current["blended"]
        else "维持在"
    )
    p = MonthlyPage(
        deck,
        4,
        "本月",
        f"本月平均获客成本{trend} {current['blended']:,} 元",
        f"渠道台账，上月 {prior['total_spend']:,} 万元 ÷ {prior['total_new']:,} 家，本月 {current['total_spend']:,} 万元 ÷ {current['total_new']:,} 家",
        "总费用除以新增付费客户数得到综合成本。逐一比较各渠道的单客成本与上期的差异。",
    )
    a = p.look
    lo, hi = min(prior["cac"] + current["cac"]), max(prior["cac"] + current["cac"])

    def position(v):
        return 204 + 407 * (v - lo) / max(1, hi - lo)

    p.text("Delta heading", 693, 92, 233, "环比变动（元）", 14, a.dim, False, "right")
    for i, (source, old, new) in enumerate(
        zip(SOURCES, prior["cac"], current["cac"], strict=True)
    ):
        y = 167 + 128 * i
        left, right = position(old), position(new)
        p.text(f"Channel {i}", MARGIN, y - 16, 110, source, 22, a.reverse, True)
        p.rect(f"Track {i}", 158, y - 0.5, 501, 1, a.track)
        p.rect(f"Link {i}", min(left, right), y - 3, abs(left - right), 6, a.dim)
        p.dot(f"Old {i}", left, y, 15, a.dim)
        p.dot(f"Core {i}", left, y, 11, a.ink)
        p.dot(f"New {i}", right, y, 15, a.flare)
        p.text(
            f"Old label {i}",
            left - 76,
            y - 48,
            152,
            f"上月 {old:,}",
            15,
            a.dim,
            False,
            "center",
        )
        p.text(
            f"New label {i}",
            right - 76,
            y + 19,
            152,
            f"本月 {new:,}",
            17,
            a.reverse,
            True,
            "center",
        )
        p.display(
            f"Delta {i}",
            683,
            y + 25,
            243,
            signed(f["cac_change"][i]),
            76,
            a.reverse,
            align="right",
        )
    return p


def mix(deck, f, prior, current):
    k = current["best"]
    name = SOURCES[k]
    p = MonthlyPage(
        deck,
        5,
        name,
        f"{name}获客成本最低，贡献了 {pct(f['customer_pct'])} 的新客",
        "渠道台账，新客按首次付费渠道归属，每家只计一次",
        "本月单客成本最低的渠道是试点候选。业务团队还需确认追加投放后的获客质量。",
    )
    a = p.look
    for i, (label, amount, unit, total, share) in enumerate(
        [
            (
                "获客费",
                current["spend"][k],
                "万元",
                current["total_spend"],
                f["spend_pct"],
            ),
            (
                "新增客户",
                current["customers"][k],
                "家",
                current["total_new"],
                f["customer_pct"],
            ),
        ]
    ):
        y = 102 + i * 194
        p.text(
            f"Metric {i}",
            MARGIN,
            y,
            485,
            f"{name}{label}　{amount:,} {unit}",
            20,
            a.ink,
            True,
        )
        w = SPAN * amount / total
        narrow_rest = SPAN - w <= 180
        p.text(
            f"Rest {i}",
            510,
            y,
            315 if narrow_rest else 416,
            f"其他渠道　{total - amount:,} {unit}",
            17,
            a.muted,
            False,
            "right",
        )
        p.rect(f"Focus share {i}", MARGIN, y + 37, w, 140, a.hot)
        p.rect(f"Rest share {i}", MARGIN + w, y + 37, SPAN - w, 140, a.pale)
        outside = w < 145
        available = 325 if outside else w - 18
        label = pct(share)
        size = min(146, int(available / (measure(label, a.face, a.bold) * 1.02)))
        p.display(
            f"Percent {i}",
            43 + (w if outside else 0),
            y + 108 + size * 0.34,
            available,
            label,
            size,
            a.ink if outside else a.reverse,
            align="center",
        )
        remainder = pct(f["rest_shares"][i])
        if narrow_rest:
            # Keep the figure next to the direct label when the pale segment is too narrow.
            p.text(
                f"Rest percent {i}", 830, y, 96, remainder, 17, a.muted, True, "right"
            )
        else:
            p.display(
                f"Rest percent {i}",
                696,
                y + 123,
                211,
                remainder,
                45,
                a.muted,
                align="right",
            )
    return p


def ledger(deck, f, prior, current):
    p = MonthlyPage(
        deck,
        6,
        "贡献利润",
        f"扣除服务和获客成本后，贡献利润为 {current['contribution']:,} 万元",
        "经营台账，贡献利润未扣除研发、管理费用及税费",
        "核对服务成本和各渠道获客费。贡献利润用于比较本期业务表现，不能当作净利润。",
    )
    a = p.look
    rows = [
        ["金额（万元）", month(prior["month"]), month(current["month"]), "环比变动"]
    ]
    for label, key in [
        ("订阅收入", "revenue"),
        ("服务成本", "service"),
        ("获客费用", "total_spend"),
        ("贡献利润", "contribution"),
    ]:
        rows.append(
            [
                label,
                f"{prior[key]:,}",
                f"{current[key]:,}",
                signed(current[key] - prior[key]),
            ]
        )
    p.display(
        "Contribution", 24, 334, 439, f"{current['contribution']:,}", 232, a.hot, "万"
    )
    p.text(
        "Profit change", MARGIN, 398, 411, f"环比  {rows[-1][-1]} 万元", 27, a.ink, True
    )
    p.rect("Ledger rule", 474, 122, 452, 1.1, a.ink)
    p.put(
        "table",
        "Financials",
        474,
        124,
        452,
        334,
        table={
            "rows": rows,
            "widths": [0.32, 0.20, 0.20, 0.28],
            "focusCell": (4, 2),
            "accent": a.hot,
            "ink": a.ink,
            "rule": a.muted,
            "padding": 3,
        },
        finance=True,
        size=18,
    )
    p.rect("Ledger base", 474, 458, 452, 1.1, a.ink)
    return p


def sensitivity(deck, f, prior, current):
    k = current["best"]
    p = MonthlyPage(
        deck,
        7,
        "本月成本",
        f"按本月成本测算，{current['budget']} 万元可新增 {f['base_new']:,} 家客户",
        "试点测算，假设渠道结构不变，客户数向下取整",
        "复核追加预算能否维持原有获客效率。两种情景使用同一预算，仅改变单客成本。",
    )
    a = p.look
    p.text(
        "Scenario",
        MARGIN,
        86,
        SPAN,
        f"{SOURCES[k]}试点，比较同一预算下的新增付费客户数",
        19,
        a.reverse,
    )
    base_size = min(
        225, int(425 / (measure(f"{f['base_new']:,}", a.face, a.bold) * 1.012 + 0.218))
    )
    for i, (label, price, n) in enumerate(
        [
            ("本月成本", current["cac"][k], f["base_new"]),
            ("成本上浮 20%", f["stress"], f["stress_new"]),
        ]
    ):
        x = MARGIN + 464 * i
        color = a.counter if i else a.reverse
        p.text(f"Case {i}", x, 156, 236, label, 21, color, True)
        p.text(
            f"Unit cost {i}",
            x + 206,
            157,
            222,
            f"{price:,} 元/家",
            19,
            color,
            False,
            "right",
        )
        p.display(f"Volume {i}", x - 8, 392, 434, f"{n:,}", base_size, color, "家")
        p.rect(f"Capacity {i}", x, 429, 428 * n / max(1, f["base_new"]), 35, color)
    return p


def approval(deck, f, prior, current):
    source = SOURCES[current["best"]]
    due = month(f["next_month"])
    p = MonthlyPage(
        deck,
        8,
        source,
        f"请财务总监于 {due} 5 日前批准 {current['budget']} 万元{source}预算",
        "下月预算提案，审批与暂停条件为管理假设",
        "请确认审批人和支出上限。达到暂停条件时，剩余预算冻结至财务复核。",
    )
    a = p.look
    p.text("Budget label", MARGIN, 150, 404, "试点预算上限", 21, a.dim)
    p.display("Budget", 24, 432, 416, str(current["budget"]), 290, a.reverse, "万")
    p.rect("Owner rule", 462, 162, 464, 1, a.flare)
    p.text("Owner", 462, 183, 464, "市场部负责投放", 26, a.reverse, True)
    p.text(
        "Launch", 462, 234, 464, f"预算仅用于{source}，每周核算获客成本。", 18, a.dim
    )
    p.rect("Decision rule", 462, 314, 464, 1, a.track)
    p.text(
        "Stop",
        462,
        336,
        464,
        f"单客成本超过 {f['stress']:,} 元时暂停投放",
        24,
        a.reverse,
        True,
    )
    p.text(
        "Review", 462, 389, 464, f"财务部于 {due}底复核新客数和实际支出。", 18, a.dim
    )
    return p


def monthly_pages(f, filename, look="signal", tiers="blocks"):
    prior, current = f["history"][-2:]
    period = current["month"]
    source = {
        "name": "示例订阅平台模拟经营数据",
        "date": period,
        "url": filename,
        "detail": "订阅收入为企业版、团队版和入门版之和，单位为万元人民币。",
    }
    deck = {
        "name": period + " 经营月报",
        "organization": "示例订阅平台（模拟案例）",
        "asOf": period,
        "sources": {"ledger": source},
        "slides": [],
        "look": look,
        "tiers": tiers,
    }
    return [
        fn(deck, f, prior, current)
        for fn in (
            headline,
            renewal,
            allocation,
            costs,
            mix,
            ledger,
            sensitivity,
            approval,
        )
    ]
