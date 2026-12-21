"""Gallery letterhead and the identity reference sheet for the two print masters."""

import re

from canvas import Canvas
from identity import manual

INK = "#101010"
GRAY = "#535352"
BLUE = "#0038FF"


def letterhead(c, b):
    c.text("practice", b["studio"], 79, 100, 90, INK, True)
    c.text("monogram", b["monogram"], 465, 88, 104, INK, True)
    c.rect("file-slip", 912, 82, 244, 144, BLUE)
    c.text("reference", f"NO. {b['reference']}", 937, 99, 27, "#FFFFFF", True)
    c.text("slash", "/", 1115, 96, 31, "#FFFFFF")
    c.text("headline", b["headline"], 936, 162, 26, "#FFFFFF", True)
    c.text("separator", "·", 1029, 161, 26, "#FFFFFF")
    c.text("disclosure", b["disclosure"], 1059, 162, 26, "#FFFFFF")

    c.text("client", b["client"], 83, 338, 36, INK, True)
    c.text("project", b["project"], 255, 338, 36, INK, True)
    c.text("area", b["area"], 548, 349, 24, INK)
    c.text("issued", "出具日期", 873, 352, 21, GRAY)
    c.rect("write-date", 978, 377, 178, 0.75, INK)
    c.text("scope", b["scope"], 84, 412, 23, GRAY)


def fees(c, tiers):
    c.rect("opening-rule", 84, 510, 1072, 0.75, INK)
    for i, (name, scope, changes, days, price) in enumerate(tiers):
        if (
            any(type(v) is not int or v < 0 for v in (changes, days, price))
            or not days
            or not price
        ):
            raise ValueError(
                "Expected nonnegative revisions, positive workdays and a positive whole-yuan fee"
            )
        y = 510 + 151 * i
        if i == 1:
            c.text("recommendation", "推荐", 84, y + 66, 20, BLUE, True)
        c.text(f"tier-{i}", name, 149, y + 50, 42, INK, True)
        c.text(f"deliverables-{i}", scope, 312, y + 36, 24, INK)
        c.text(
            f"plan-{i}",
            f"{days} 个工作日   /   {changes} 轮修改",
            313,
            y + 84,
            21,
            GRAY,
        )
        c.text(f"price-{i}", f"¥{price:,}", 1154, y + 34, 68, INK, align="right")
        c.rect(f"rule-{i}", 84, y + 151, 1072, 0.75, INK)


def settlement(c, b):
    c.text("schedule", "排期与付款", 83, 1037, 27, INK, True)
    paid = 0
    for i, (phase, note, payment) in enumerate(b["milestones"]):
        if not re.fullmatch(r"[1-9][0-9]?%", payment):
            raise ValueError("Each milestone requires a positive percentage")
        x = 84 + 365 * i
        paid += int(payment[:-1])
        c.text(f"payment-{i}", payment, x - 1, 1101, 47, INK)
        c.text(f"phase-{i}", phase, x + 122, 1120, 23, INK, True)
        c.text(f"milestone-{i}", note, x, 1175, 21, GRAY)
    if paid != 100:
        raise ValueError("Payment shares must add to 100")

    c.rect("terms-rule", 84, 1267, 1072, 0.75, INK)
    c.text("terms-title", "报价条款", 84, 1313, 23, INK, True)
    for i, term in enumerate(b["terms"]):
        c.text(f"term-{i}", term, 312, 1313 + i * 39, 21, GRAY)
    for i, (x, label, end) in enumerate(
        [(84, "选定档位", 270), (312, "客户签字", 764), (814, "签署日期", 1156)]
    ):
        c.rect(f"write-{i}", x, 1545, end - x, 0.75, INK)
        c.text(f"field-{i}", label, x, 1562, 21, INK)
    c.text("contact", b["contact"], 84, 1633, 22, GRAY)
    c.text("page", "01    /    01", 1152, 1633, 21, GRAY, align="right")


def quote(c, b):
    if len(b["tiers"]) != 3 or len(b["milestones"]) != 3 or len(b["terms"]) != 3:
        raise ValueError("Expected three tiers, milestones and terms")
    letterhead(c, b)
    fees(c, b["tiers"])
    settlement(c, b)


def create(row, brief):
    brand = row["canvas"] == "client-brand"
    c = Canvas(row["id"], row["size"], "#F8F7F4" if brand else "#FFFFFF")
    (manual if brand else quote)(c, brief)
    return c.doc()
