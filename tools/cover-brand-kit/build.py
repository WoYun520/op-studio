"""Generate editable social covers or unsigned client sheets offline."""

import argparse
import json
import tempfile
from pathlib import Path

import clients
import social
from canvas import HERE, MASTERS, configure, save
from preflight import cover_copy_lint, load_policy, signature_for
from print_pdf import publish
from proofs import render


def example(name):
    return json.loads((HERE / "briefs" / (name + ".json")).read_bytes())


def compose(brief, watermark="none", signature="", policy=None):
    name = brief["id"]
    row = MASTERS[name]
    mark = signature_for(row, watermark, signature)
    fields = example(name).keys() | {"source", "disclosure", "subtitle"}
    if brief.keys() - fields:
        raise ValueError("Unknown brief fields")
    lines = brief["headline"].split("\n")
    if len(lines) > 2 or any(not line.strip() for line in lines):
        raise ValueError("Expected one or two headline lines")
    if row["canvas"] == "card-4x3" and brief["before"] == brief["after"]:
        raise ValueError("Comparison requires a change")
    doc = (
        clients.create(row, brief)
        if row["canvas"].startswith("client-")
        else social.create(row, brief, mark)
    )
    cover_copy_lint(row, brief, doc, mark, load_policy(policy))
    return doc


def build(brief, out, **options):
    doc = compose(brief, **options)
    (board,) = doc["children"]
    name = board["id"]
    base = out / name
    save(base.with_suffix(".op"), doc)
    # Render the serialized layers to catch round-trip errors.
    (board,) = json.loads(base.with_suffix(".op").read_bytes())["children"]
    render(board).save(base.with_suffix(".png"))
    if MASTERS[name]["canvas"].startswith("client-"):
        report = publish(
            board, base.with_suffix(".pdf"), base.with_suffix(".proof.png")
        )
        save(base.with_suffix(".json"), report)
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "brief", nargs="?", type=Path, help="Defaults to all six samples"
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--policy", type=Path)
    parser.add_argument("--watermark", choices=["none", "custom"], default="none")
    parser.add_argument("--signature", default="")
    parser.add_argument("--latin-font", type=Path)
    parser.add_argument("--cjk-font", type=Path)
    args = parser.parse_args()
    configure(args.latin_font, args.cjk_font)
    briefs = (
        [json.loads(args.brief.read_bytes())]
        if args.brief
        else [example(n) for n in MASTERS]
    )
    args.out.mkdir(parents=True, exist_ok=True)
    if any(args.out.iterdir()):
        parser.error("Please choose an empty output directory")
    with tempfile.TemporaryDirectory(dir=args.out) as scratch:
        for brief in briefs:
            build(
                brief,
                Path(scratch),
                watermark=args.watermark,
                signature=args.signature,
                policy=args.policy,
            )
        for item in Path(scratch).iterdir():
            item.rename(args.out / item.name)


if __name__ == "__main__":
    main()
