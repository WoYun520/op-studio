"""Build and verify editable PowerPoint and OpenPencil documents from a local blueprint."""

import argparse
import re
from pathlib import Path

from delivery import check_boards, delivery, options, save_json
from render import review
from validate_deck import HERE, forbid_arguments, read, require


def run(source, out, stem=None, renderer="none", marks=(), patterns=()):
    from build_pro_pptx import build
    from export_op_deck import export
    from layout import pages
    from stage import render_plates
    from verify_pptx import verify

    deck = read(source, marks, patterns)
    stem = stem or f"pro-editable-deck-{len(deck['slides'])}p"
    require(
        re.fullmatch(r"[\w-]+", stem),
        "Use letters, numbers, underscores and hyphens for --stem",
    )
    with delivery(out) as stage:
        layout = pages(deck, stage)
        pptx = stage / f"{stem}.pptx"
        op = pptx.with_suffix(".op")
        render_plates(layout, stage / "plates")
        build(layout, pptx)
        counts = verify(layout, pptx)
        export(layout, op)
        counts.update(boards=check_boards(op, layout), **review(pptx, layout, renderer))
        save_json(stage / "checks.json", counts)
        save_json(stage / "deck.json", deck)
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", type=Path, default=HERE / "deck.json")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--stem")
    forbid_arguments(parser)
    args = options(parser)
    print(
        run(
            args.source,
            args.out,
            args.stem,
            args.renderer,
            args.forbid_mark,
            args.forbid_pattern,
        )
    )
