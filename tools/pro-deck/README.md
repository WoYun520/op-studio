# Pro Deck

Build native PowerPoint and editable OpenPencil documents offline with Python 3.11+.
The example numbers, decisions and print studio are fictional. The twelve-slide
proposal uses three geometric illustrations drawn by `stage.py`. No download,
Office installation, browser, Rust workspace or external service is needed for the core build.

From this directory, install `requirements.txt` in a virtual environment once.
Use a separate empty destination for each delivery.

```sh
python -m pip install -r requirements.txt
python -m unittest -v test_pro_deck test_monthly
python build_pro_deck.py deck.json --out proposal
python build_monthly_report.py --csv data/month1_raw.csv --out october
python build_monthly_report.py --csv data/month2_raw.csv --out november
python verify_facts.py --csv november/data/month2_raw.csv --facts november/facts.md \
  --pptx november/monthly-report.pptx --op november/monthly-report.op
```

## Monthly reports

Use the exact sample CSV header, UTF-8 and at least six consecutive months ending
in the reporting month. Amounts in `_wan` are tens of thousands of CNY, counts in
`_new` are distinct new customers. Inputs are whole numbers from 1 through 99999.
Renewals and service cost may be zero. Renewals are included in revenue. Allocate
each customer to one channel. The proposed pilot budget is separate from spend.
The example copy, deadlines, approval roles and cost assumptions are illustrative.

The generator writes the source snapshot, `facts.md` with formulas and rounding,
an eight-slide PPTX, a matching eight-board .op and `verification.json`. It uses
decimal arithmetic. The independent verifier recomputes from positional CSV fields
with fractions and compares sums, dates, workbook ranges, cached data, the native
table, typography, colored marks and editable text in both outputs. Try
`--look ledger`, `--look marine` or `--tiers circles` for other layouts.

## Proposal

Start with `deck.json` and its schema. Source fields are citations only. The
`photos` registry selects local code motifs. Each 3840 × 2160 backplate is locked
beneath editable type, tables, charts, connectors and timeline shapes. The .op
stores chart geometry and text. The PPTX embeds an Excel workbook for each
native chart. Changing one delivery does not synchronize the other. Edit the
source and rebuild to refresh both. Check `checks.json` for object counts.

Both `validate_deck.py` and `build_pro_deck.py` accept repeatable
`--forbid-mark TEXT` and `--forbid-pattern REGEX` on the blueprint. They normalize
Unicode width and ignore case. Only use trusted regular expressions.

## Local type and optional Office checks

Set `--font`, `--cjk-font`, `--display-font` or `--serif-font` to a local font
file, or use `PRO_DECK_FONT`, `PRO_DECK_CJK_FONT`, `PRO_DECK_DISPLAY_FONT` and
`PRO_DECK_SERIF_FONT`. Otherwise the tools probe system fonts and fall back to
estimated advances. Install the chosen families on viewing machines. Check
line breaks after changing type. The tools distribute no font files.

Both builders default to `--renderer none`. Use `--renderer auto` to probe
PowerPoint on macOS and then `soffice` on PATH. Select either backend with
`--renderer powerpoint` or `--renderer soffice`. Supply the app bundle or
executable with `--renderer-path`. The corresponding defaults are
`PRO_DECK_RENDERER` and `PRO_DECK_RENDERER_PATH`. PowerPoint uses macOS
Automation to export a unique temporary copy. A missing backend prints SKIP.
An available backend must export a PDF that passes page, title, font embedding
and chart-label readback. Check local font embedding permissions before
distributing Office PDFs.

For a sandboxed PowerPoint installation the scratch directory defaults to
the app's local data container when present. If HOME is isolated, set
`PRO_DECK_OFFICE_TMP` to a temporary directory writable by PowerPoint.
The PDF reader is loaded only for this optional check.
