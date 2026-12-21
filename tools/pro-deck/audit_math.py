"""Independent reference calculations from the input columns using rational arithmetic."""

import csv
import json
import re
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

from validate_deck import require


def nearest(q):
    sign = -1 if q < 0 else 1
    return sign * int(abs(q) + Fraction(1, 2))


def percentage(q):
    tenths = nearest(q * 1000)
    return f"{'-' if tenths < 0 else ''}{abs(tenths) // 10}.{abs(tenths) % 10}"


def read_ledger(csv_file, facts):
    # Deliberately independent of the builder's dictionary mapping and Decimal code.
    raw = facts.read_text(encoding="utf-8")
    f = json.loads(raw.split("```json\n")[1].split("```")[0])
    with csv_file.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.reader(stream))
    require(len(rows) >= 7 and len(f["history"]) == 6, "Incomplete history")
    upcoming = None
    for line, rec in zip(rows[-6:], f["history"], strict=True):
        first = date.fromisoformat(line[0] + "-01")
        require(not upcoming or first == upcoming, "Date mismatch")
        upcoming = (first + timedelta(days=32)).replace(day=1)
        (
            enterprise,
            team,
            starter,
            renewal,
            service,
            ps,
            pn,
            cs,
            cn,
            ads,
            adn,
            budget,
        ) = map(int, line[1:])
        top_line = enterprise + team + starter
        spend, count = ps + cs + ads, pn + cn + adn
        tiers = [enterprise, team, starter]
        rates = [Fraction(10000 * a, b) for a, b in ((ps, pn), (cs, cn), (ads, adn))]
        expected = {
            "month": line[0],
            "revenue": top_line,
            "tiers": tiers,
            "renewal": renewal,
            "new_revenue": top_line - renewal,
            "service": service,
            "spend": [ps, cs, ads],
            "customers": [pn, cn, adn],
            "total_spend": spend,
            "total_new": count,
            "cac": list(map(nearest, rates)),
            "blended": nearest(Fraction(spend * 10000, count)),
            "contribution": top_line - service - spend,
            "leader": max(range(3), key=tiers.__getitem__),
            "best": min(range(3), key=rates.__getitem__),
            "budget": budget,
        }
        require(rec == expected, f"Ledger mismatch in {line[0]}")
        require(
            0 <= renewal <= top_line and rec["new_revenue"] + renewal == top_line,
            "Revenue mix mismatch",
        )
    old, now = f["history"][-2:]
    k = now["best"]
    share = Fraction(now["renewal"], top_line)
    exact = [Fraction(1000 * amount, top_line) for amount in tiers]
    # Independently allocate remaining tenths by the largest outstanding deficit.
    portions = list(map(int, exact))
    while sum(portions) < 1000:
        j = max(range(3), key=lambda i: exact[i] - portions[i])
        portions[j] += 1
    shares = [percentage(Fraction(v, 1000)) for v in portions]
    rest = [
        percentage(Fraction(1000 - nearest(1000 * v), 1000))
        for v in (
            Fraction(now["spend"][k], spend),
            Fraction(now["customers"][k], count),
        )
    ]
    expected = {
        "history": f["history"],
        "delta": top_line - old["revenue"],
        "growth": percentage(Fraction(top_line, old["revenue"]) - 1),
        "renewal_pct": percentage(share),
        "renewal_pp": percentage(share - Fraction(old["renewal"], old["revenue"])),
        "dots": nearest(100 * share),
        "tier_pct": shares[now["leader"]],
        "tier_shares": shares,
        "rest_shares": rest,
        "cac_change": [nearest(r) - v for r, v in zip(rates, old["cac"], strict=True)],
        "spend_pct": percentage(Fraction(now["spend"][k], spend)),
        "customer_pct": percentage(Fraction(now["customers"][k], count)),
        "stress": nearest(rates[k] * Fraction(6, 5)),
        "base_new": int(budget * 10000 / rates[k]),
        "stress_new": int(budget * 10000 / (rates[k] * Fraction(6, 5))),
        "next_month": upcoming.strftime("%Y-%m"),
    }
    require(f == expected, "Totals, percentages, dates or scenario calculations differ")
    # Re-serialize only after the independent checks, to detect edits to the readable prose as well.
    from monthly_facts import write_facts

    with TemporaryDirectory() as tmp:
        copy = Path(tmp) / "ledger.md"
        write_facts(csv_file, copy, expected)
        require(
            copy.read_text(encoding="utf-8") == raw,
            "Human-readable ledger or source digest differs",
        )
    return f


def comparison(n):
    return f"{n:+,}" if n else "0"


def numbers(text):
    return re.findall(r"[+-]?\d+(?:,\d{3})*(?:\.\d+)?%?", text)


def expectations(f):
    """Bind numbers to roles and periods. Matching a value anywhere else is insufficient."""
    prev, cur = f["history"][-2:]
    k, leader = cur["best"], cur["leader"]
    month = int(cur["month"][-2:])
    last = int(prev["month"][-2:])
    due = int(f["next_month"][-2:])
    channel = ("伙伴推荐", "内容营销", "付费广告")[k]
    plan = ("企业版", "团队版", "入门版")[leader]
    focus = [
        f"{month} 月",
        "续约",
        plan,
        "本月",
        channel,
        "贡献利润",
        "本月成本",
        channel,
    ]
    checks = [
        {
            "Source": numbers(cur["month"]) + (["1%"] if n == 2 else []),
            "Folio": [str(n)],
        }
        for n in range(1, 9)
    ]

    def pct(key):
        return f[key].removesuffix(".0") + "%"

    delta = f["delta"]
    checks[0].update(
        Title=[str(month), f"{cur['revenue']:,}"],
        Report=[cur["month"][:4]],
        Growth=[("+" if delta > 0 else "") + pct("growth")],
        Change=[str(last)] + ([f"{abs(delta):,}"] if delta else []),
    )
    checks[0]["Revenue total"] = [f"{cur['revenue']:,}"]
    checks[1].update(
        Title=[pct("renewal_pct")],
        **{
            "Sales mix": [f"{cur['renewal']:,}", f"{cur['new_revenue']:,}"],
            "Renewal share": [pct("renewal_pct")],
            "Mix change": [f"{abs(float(f['renewal_pp'])):g}"]
            if float(f["renewal_pp"])
            else [],
        },
    )
    checks[2]["Title"] = [pct("tier_pct")]
    checks[3]["Source"].extend(
        f"{record[key]:,}"
        for record in (prev, cur)
        for key in ("total_spend", "total_new")
    )
    checks[3]["Title"] = (
        [f"{prev['blended']:,}"] if prev["blended"] != cur["blended"] else []
    ) + [f"{cur['blended']:,}"]
    for i in range(3):
        checks[2][f"Tier amount {i}"] = [f"{cur['tiers'][i]:,}"]
        checks[2][f"Tier share {i}"] = [f["tier_shares"][i].removesuffix(".0") + "%"]
        checks[3][f"Old label {i}"] = [f"{prev['cac'][i]:,}"]
        checks[3][f"New label {i}"] = [f"{cur['cac'][i]:,}"]
        checks[3][f"Delta {i}"] = [comparison(f["cac_change"][i])]
    checks[4]["Title"] = [pct("customer_pct")]
    for i, (field, share) in enumerate(
        [("spend", "spend_pct"), ("customers", "customer_pct")]
    ):
        checks[4][f"Metric {i}"] = [f"{cur[field][k]:,}"]
        checks[4][f"Rest {i}"] = [f"{sum(cur[field]) - cur[field][k]:,}"]
        checks[4][f"Percent {i}"] = [pct(share)]
        checks[4][f"Rest percent {i}"] = [f["rest_shares"][i].removesuffix(".0") + "%"]
    checks[5]["Title"] = [f"{cur['contribution']:,}"]
    checks[5]["Contribution"] = checks[5]["Title"]
    checks[5]["Profit change"] = [
        comparison(cur["contribution"] - prev["contribution"])
    ]
    checks[6].update(
        Title=[str(cur["budget"]), f"{f['base_new']:,}"],
        **{
            "Unit cost 0": [f"{cur['cac'][k]:,}"],
            "Unit cost 1": [f"{f['stress']:,}"],
            "Case 1": ["20%"],
            "Volume 0": [f"{f['base_new']:,}"],
            "Volume 1": [f"{f['stress_new']:,}"],
        },
    )
    checks[7].update(
        Title=[str(due), "5", str(cur["budget"])],
        Budget=[str(cur["budget"])],
        Stop=[f"{f['stress']:,}"],
        Review=[str(due)],
    )
    table = [["金额（万元）", f"{last} 月", f"{month} 月", "环比变动"]]
    for label, key in [
        ("订阅收入", "revenue"),
        ("服务成本", "service"),
        ("获客费用", "total_spend"),
        ("贡献利润", "contribution"),
    ]:
        table.append(
            [label, f"{prev[key]:,}", f"{cur[key]:,}", comparison(cur[key] - prev[key])]
        )
    return checks, focus, table
