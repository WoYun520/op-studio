"""Validate a Pro Deck blueprint, including cross-references and data invariants."""

import argparse
import json
import math
import re
import unicodedata
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

HERE = Path(__file__).resolve().parent
SCHEMA = json.loads((HERE / "deck-schema.json").read_text("utf-8"))
BANNED = re.compile(r"C8FF00|[✳✻✺✴✵✹✽❋✦✧·•]|lorem ipsum|占位文案|待补充", re.IGNORECASE)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def charts(content):
    return [content["chart"]] if "chart" in content else content.get("charts", [])


def series_values(chart, series):
    values = series["values"]
    return [v / sum(values) for v in values] if chart.get("normalize") else values


def forbid_arguments(parser):
    parser.add_argument(
        "--forbid-mark",
        action="append",
        default=[],
        help="Reject a literal mark (repeatable)",
    )
    parser.add_argument(
        "--forbid-pattern",
        action="append",
        default=[],
        help="Reject a Python regular expression (repeatable)",
    )


def check_copy(text, marks=(), patterns=()):
    def normalize(value):
        return unicodedata.normalize("NFKC", value)

    value = normalize(text)
    for mark in marks:
        require(
            mark.strip() and normalize(mark).casefold() not in value.casefold(),
            "Forbidden mark",
        )
    for pattern in patterns:
        require(
            pattern.strip() and not re.search(normalize(pattern), value, re.IGNORECASE),
            "Forbidden pattern",
        )


def validate(deck, marks=(), patterns=()):
    checker = Draft202012Validator(SCHEMA, format_checker=FormatChecker())
    error = next(checker.iter_errors(deck), None)
    if error:
        raise ValueError(f"{error.json_path}: {error.message}")
    check_copy(json.dumps(deck, ensure_ascii=False), marks, patterns)
    for source in deck["sources"].values():
        require(source["date"] <= deck["asOf"], f"Future source: {source['url']}")
    for i, slide in enumerate(deck["slides"], 1):
        loc = f"P{i:02d} {slide['layout']}"
        c = slide["content"]
        require(
            not BANNED.search(json.dumps(slide, ensure_ascii=False)),
            f"{loc}: forbidden copy",
        )
        require(set(slide["refs"]) <= deck["sources"].keys(), f"{loc}: unknown source")
        require(
            "photo" not in slide or slide["photo"] in deck["photos"],
            f"{loc}: unknown photo",
        )
        require(
            slide["refs"] or slide.get("basis") or slide["layout"] == "cover-editorial",
            f"{loc}: give sources or identify proposal assumptions with basis",
        )
        for chart in charts(c):
            require(chart["ref"] in slide["refs"], f"{loc}: missing chart citation")
            names = chart["categories"]
            require(len(names) == len(set(names)), f"{loc}: repeated categories")
            for series in chart["series"]:
                data = series["values"]
                require(
                    len(data) == len(names), f"{loc}: category/value length mismatch"
                )
                require(
                    all(math.isfinite(v) for v in data),
                    f"{loc}: non-finite chart value",
                )
                if chart.get("normalize"):
                    require(
                        min(data) >= 0 and sum(data) > 0 and "%" in chart["format"],
                        f"{loc}: invalid share distribution",
                    )
        if "table" in c:
            t = c["table"]
            w = t["widths"]
            require(
                all(i < len(t["rows"]) for i in t.get("totals", [])),
                f"{loc}: unknown total row",
            )
            require(
                math.isclose(sum(w), 1) and t.get("focus", 0) < len(w),
                f"{loc}: invalid column widths or focus",
            )
            require(all(len(row) == len(w) for row in t["rows"]), f"{loc}: uneven row")
        for phase in c.get("phases", []):
            require(
                phase["start"] <= phase["end"], f"{loc}: phase ends before it starts"
            )
    return deck


def read(path, marks=(), patterns=()):
    return validate(json.loads(Path(path).read_text("utf-8")), marks, patterns)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?", default=HERE / "deck.json")
    forbid_arguments(parser)
    args = parser.parse_args()
    deck = read(args.source, args.forbid_mark, args.forbid_pattern)
    print(f"PASS: {len(deck['slides'])} slides")
