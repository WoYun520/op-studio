"""Compute the monthly ledger with exact decimal inputs. No narrative or layout here."""

import csv
import json
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from hashlib import sha256
from pathlib import Path

TIERS = ("enterprise", "team", "starter")
CHANNELS = ("partner", "content", "ads")
HEAD = [
    "month",
    *(k + "_wan" for k in TIERS),
    "renewal_wan",
    "service_wan",
    *(k + suffix for k in CHANNELS for suffix in ("_wan", "_new")),
    "pilot_wan",
]


def shift(period, offset=1):
    year, index = divmod(int(period[:4]) * 12 + int(period[5:]) - 1 + offset, 12)
    return f"{year:04d}-{index + 1:02d}"


def rounded(value, places=0):
    result = Decimal(value).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    return result if result else abs(result)


def compute(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != HEAD:
            raise ValueError("Use the columns in data/month1_raw.csv in order")
        rows = list(reader)
    if len(rows) < 6:
        raise ValueError(
            "Need at least six consecutive months ending with the report month"
        )
    periods = []
    for row in rows:
        period = row.pop("month")
        if (
            datetime.strptime(period, "%Y-%m").strftime("%Y-%m") != period
            or periods
            and shift(periods[-1]["month"]) != period
        ):
            raise ValueError(f"Expected consecutive YYYY-MM dates at {period}")
        if set(row) != set(HEAD[1:]) or any(
            not (s and s.isascii() and s.isdecimal()) for s in row.values()
        ):
            raise ValueError(f"Expected whole 万元 and customer counts at {period}")
        nums = {k: int(v) for k, v in row.items()}
        if any(
            v > 99999 or v < (0 if k in ("renewal_wan", "service_wan") else 1)
            for k, v in nums.items()
        ):
            raise ValueError(f"Invalid amount or count at {period}")
        tiers = [nums[k + "_wan"] for k in TIERS]
        revenue = sum(tiers)
        renewal = nums["renewal_wan"]
        if renewal > revenue:
            raise ValueError(f"Renewal exceeds revenue at {period}")
        costs = [nums[k + "_wan"] for k in CHANNELS]
        customers = [nums[k + "_new"] for k in CHANNELS]
        cac = [
            10000 * Decimal(cost) / n for cost, n in zip(costs, customers, strict=True)
        ]
        periods.append(
            {
                "month": period,
                "revenue": revenue,
                "tiers": tiers,
                "renewal": renewal,
                "new_revenue": revenue - renewal,
                "service": nums["service_wan"],
                "spend": costs,
                "customers": customers,
                "total_spend": sum(costs),
                "total_new": sum(customers),
                "cac": [int(rounded(v)) for v in cac],
                "blended": int(rounded(10000 * Decimal(sum(costs)) / sum(customers))),
                "contribution": revenue - nums["service_wan"] - sum(costs),
                "leader": tiers.index(max(tiers)),
                "best": cac.index(min(cac)),
                "budget": nums["pilot_wan"],
            }
        )
    prev, now = periods[-2:]
    i = now["best"]

    def percent(part, whole):
        return str(rounded(Decimal(part) * 100 / whole, 1))

    def share(row):
        return Decimal(row["renewal"]) * 100 / row["revenue"]

    # Apportion exactly 1,000 tenths of a percent, with stable tie breaking.
    quotients = [divmod(value * 1000, now["revenue"]) for value in now["tiers"]]
    tenths = [q for q, _ in quotients]
    for index in sorted(range(3), key=lambda j: -quotients[j][1])[: 1000 - sum(tenths)]:
        tenths[index] += 1
    shares = [f"{v // 10}.{v % 10}" for v in tenths]
    delta = now["revenue"] - prev["revenue"]
    pilot = now["budget"] * now["customers"][i]
    cost = now["spend"][i]
    return {
        "history": periods[-6:],
        "delta": delta,
        "growth": percent(delta, prev["revenue"]),
        "renewal_pct": str(rounded(share(now), 1)),
        "dots": int(rounded(share(now))),
        "renewal_pp": str(rounded(share(now) - share(prev), 1)),
        "tier_pct": shares[now["leader"]],
        "tier_shares": shares,
        "cac_change": [v - u for u, v in zip(prev["cac"], now["cac"], strict=True)],
        "spend_pct": percent(cost, now["total_spend"]),
        "customer_pct": percent(now["customers"][i], now["total_new"]),
        "rest_shares": [
            str(100 - Decimal(percent(now[k][i], now[total])))
            for k, total in [("spend", "total_spend"), ("customers", "total_new")]
        ],
        # The stress case raises cost by exactly one fifth before flooring volume.
        "stress": int(rounded(Decimal(12000 * cost) / now["customers"][i])),
        "base_new": pilot // cost,
        "stress_new": 5 * pilot // (6 * cost),
        "next_month": shift(now["month"]),
    }


def write_facts(source: Path, dest: Path, f):
    prev, now = f["history"][-2:]
    k = now["best"]
    lines = [
        f"# 示例订阅平台订阅业务经营月报　{now['month']}",
        "虚构 SaaS 经营模板，全部数据为模拟值，不代表企业披露或投资建议。",
        f"输入文件 `{source.name}`　SHA-256 `{sha256(source.read_bytes()).hexdigest()}`",
        "金额单位为万元人民币，获客成本为元/家，客户数为家。月度订阅收入按当月确认额统计。",
        "每行的版本顺序为企业版、团队版、入门版。渠道顺序为伙伴推荐、内容营销、付费广告。",
        "## 近六个月的核算",
        "| 月份 | 三个版本收入之和 | 续约 + 首购 | 获客费合计 | 新客合计 | 收入 − 服务成本 − 获客费 = 贡献利润 |",
        "|---|---|---|---|---|---|",
    ]

    def summed(nums):
        return " + ".join(map(str, nums)) + " = " + str(sum(nums))

    for row in f["history"]:
        lines.append(
            f"| {row['month']} | {summed(row['tiers'])} | {summed([row['renewal'], row['new_revenue']])} | "
            f"{summed(row['spend'])} | {summed(row['customers'])} | {row['revenue']} − "
            f"{row['service']} − {row['total_spend']} = {row['contribution']} |"
        )
    lines += [
        "",
        "## 本期变动",
        "",
        f"- 收入环比 ({now['revenue']} − {prev['revenue']}) ÷ {prev['revenue']} = {f['growth']}%，差额 {f['delta']} 万元。",
        f"- 续约占比 {now['renewal']} ÷ {now['revenue']} = {f['renewal_pct']}%，减去上期 {prev['renewal']} ÷ {prev['revenue']}，变化 {f['renewal_pp']} 个百分点。点阵为 {f['dots']} + {100 - f['dots']} = 100。",
        f"- 最大版本收入 {max(now['tiers'])} ÷ {now['revenue']} = {f['tier_pct']}%。各版本面积与未舍入收入成正比。",
        "- 三个版本占比按收入比例分配 1,000 个 0.1 百分点单位。先向下取整，余数从大到小补齐，并列按列序。"
        + " + ".join(f"{v}%" for v in f["tier_shares"])
        + " = 100%。",
        "- 分渠道与综合获客成本 = 对应获客费 × 10000 ÷ 新客数。新客按单一渠道归因。",
    ]
    for row in [prev, now]:
        lines.append(
            f"- {row['month']} 各渠道 {row['cac']} 元，综合 {row['blended']} 元。"
        )
    lines += [
        f"- 各渠道本期减上期 {f['cac_change']} 元。最低成本渠道的费用占比 {now['spend'][k]} ÷ {now['total_spend']} = {f['spend_pct']}%，新客占比 {now['customers'][k]} ÷ {now['total_new']} = {f['customer_pct']}%。",
        f"- 其余渠道占比按显示值补齐。获客费 {f['spend_pct']}% + {f['rest_shares'][0]}% = 100%，新客 {f['customer_pct']}% + {f['rest_shares'][1]}% = 100%。",
        f"- 基准获客数 = 向下取整（{now['budget']} × {now['customers'][k]} ÷ {now['spend'][k]}）。压力情景在取整前再除以 1.2。",
        f"- 提案假设于 {f['next_month']}-05 前批准，月底复核。预算 {now['budget']} 万元，按当前渠道成本可获 {f['base_new']} 家。若成本提高 20% 至约 {f['stress']} 元，可获 {f['stress_new']} 家。",
        "",
        "金额及户数输入为整数。除版本占比外，百分比和百分点四舍五入到一位小数，点数与单客成本四舍五入到整数。哑铃差额按显示端点相减。预算情景用原始成本计算，新增客户数向下取整。并列时选表中首项。",
        "贡献利润未扣研发、管理与税费。试点按等额预算比较两种成本假设，不保证未来转化效果。",
        "",
        "## 复核数据",
        "",
        "```json\n"
        + json.dumps(f, ensure_ascii=False, sort_keys=True, indent=2)
        + "\n```",
    ]
    dest.write_text(
        "\n\n".join(lines[:6]) + "\n\n" + "\n".join(lines[6:]) + "\n", encoding="utf-8"
    )
