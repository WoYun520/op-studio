"""Build and independently reconcile one monthly PPTX and editable .op from a CSV."""

import argparse
import shutil
from pathlib import Path

from delivery import check_boards, delivery, options, save_json
from monthly_facts import compute, write_facts
from render import review


def run(csv, out, look="signal", tiers="blocks", renderer="none"):
    from build_pro_pptx import build
    from export_op_deck import export
    from monthly_layout import monthly_pages
    from verify_facts import verify

    with delivery(out) as stage:
        (stage / "data").mkdir()
        snapshot = stage / "data" / csv.name
        shutil.copyfile(csv, snapshot)
        ledger = compute(snapshot)
        layout = monthly_pages(ledger, snapshot.name, look, tiers)
        pptx = stage / "monthly-report.pptx"
        op = pptx.with_suffix(".op")
        facts = stage / "facts.md"
        write_facts(snapshot, facts, ledger)
        build(layout, pptx)
        export(layout, op)
        checks = verify(snapshot, facts, pptx, op, look, tiers)
        checks.update(boards=check_boards(op, layout), **review(pptx, layout, renderer))
        save_json(stage / "verification.json", checks)
    return checks


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--look", choices=("signal", "ledger", "marine"), default="signal"
    )
    parser.add_argument("--tiers", choices=("blocks", "circles"), default="blocks")
    args = options(parser)
    checks = run(args.csv, args.out, args.look, args.tiers, args.renderer)
    print(checks["period"], args.out)
