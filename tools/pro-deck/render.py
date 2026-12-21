"""Opt-in Office PDF export. Inspect a disposable copy, never an open presentation."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

from validate_deck import require

EXPORT = """
on run argv
    set f to item 1 of argv
    set filename to item 2 of argv
    set target to item 3 of argv
    set office to item 4 of argv
    using terms from application id "com.microsoft.Powerpoint"
        tell application office
            open POSIX file f
            set p to presentation filename
            try
                save p in (POSIX file target) as save as PDF
            on error errmsg number errcode
                close p saving no
                error errmsg number errcode
            end try
            close p saving no
        end tell
    end using terms from
end run
"""


def renderer(engine):
    override = os.getenv("PRO_DECK_RENDERER_PATH")
    if (
        engine in ("auto", "powerpoint")
        and sys.platform == "darwin"
        and shutil.which("osascript")
    ):
        if override:
            app = Path(override)
        else:
            probe = subprocess.run(
                [
                    "osascript",
                    "-e",
                    'POSIX path of (path to application id "com.microsoft.Powerpoint" without activating)',
                ],
                text=True,
                capture_output=True,
                check=False,
                timeout=20,
            )
            app = Path(probe.stdout.strip())
        if app.suffix == ".app" and app.is_dir():
            return "powerpoint", app
    if engine in ("soffice", "auto"):
        command = shutil.which(override or "soffice")
        if command and Path(command).is_file():
            return "soffice", command
    return None, None


def export_pdf(pptx, backend, executable):
    scratch = None
    if backend == "powerpoint":
        default = (
            Path.home() / "Library" / "Containers" / "com.microsoft.Powerpoint" / "Data"
        )
        scratch = os.getenv("PRO_DECK_OFFICE_TMP") or (
            default if default.is_dir() else None
        )
    with tempfile.TemporaryDirectory(dir=scratch) as temp:
        tmp = Path(temp)
        src = tmp / f"sample-{uuid4().hex}.pptx"
        pdf = src.with_suffix(".pdf")
        shutil.copyfile(pptx, src)
        if backend == "powerpoint":
            subprocess.run(
                ["osascript", "-", src, src.name, pdf, executable],
                input=EXPORT,
                text=True,
                check=True,
                timeout=150,
            )
        else:
            subprocess.run(
                [
                    executable,
                    f"-env:UserInstallation={(tmp / 'profile').as_uri()}",
                    "--headless",
                    "--convert-to",
                    "pdf",
                    "--outdir",
                    tmp,
                    src,
                ],
                check=True,
                timeout=150,
            )
        shutil.copyfile(pdf, pptx.with_suffix(".pdf"))


def review(pptx, pages, engine):
    if engine == "none":
        message = "SKIP Office PDF readback (opt in with --renderer auto)"
    else:
        backend, executable = renderer(engine)
        if backend:
            export_pdf(pptx, backend, executable)
            return read_pdf(pptx.with_suffix(".pdf"), pages, backend)
        message = (
            f"SKIP {engine} PDF readback (requires PowerPoint on macOS or soffice)"
        )
    print(message, file=sys.stderr)
    return {"renderer": None, "reason": message}


def read_pdf(path, pages, backend):
    import pypdfium2 as pdfium

    from export_op_deck import number
    from validate_deck import series_values

    labels = 0
    fonts = []
    with pdfium.PdfDocument(path) as doc:
        require(len(doc) == len(pages), "Incorrect PDF page count")
        for page, expected in zip(doc, pages, strict=True):
            width, height = page.get_size()
            require(abs(width / height - 16 / 9) < 0.001, "Bad PDF geometry")
            words = page.get_textpage()
            text = "".join(words.get_text_bounded().split())
            require(
                "".join(expected.title.split()) in text,
                f"PDF page {expected.number} lost title",
            )
            page_fonts = set()
            for obj in page.get_objects(filter=[pdfium.raw.FPDF_PAGEOBJ_TEXT]):
                font = obj.get_font()
                name = font.get_base_name().split("+")[-1]
                require(font.is_embedded, f"Unembedded PDF font {name}")
                page_fonts.add(name)
            require(page_fonts, "Rasterized PDF page")
            fonts.append(sorted(page_fonts))
            for item in expected.items:
                if item.kind != "chart":
                    continue
                chart = item.data["chart"]
                clip = words.get_text_bounded(
                    item.x - 4,
                    height - item.y - item.h - 4,
                    item.x + item.w + 4,
                    height - item.y + 4,
                )
                text = "".join(clip.split()).replace("−", "-").replace(",", ".")
                for series in chart["series"]:
                    for v in series_values(chart, series):
                        label = number(v, chart["format"])
                        require(
                            label in text,
                            f"PDF page {expected.number} lost chart label {label}",
                        )
                        text = text.replace(label, "", 1)
                        labels += 1
    return {
        "renderer": backend,
        "pdf_pages": len(pages),
        "fonts_by_page": fonts,
        "pdf_chart_labels": labels,
    }
