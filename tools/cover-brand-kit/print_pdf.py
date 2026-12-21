"""Vector companion for the two solid-paint client boards, from their .op coordinates."""

from collections import Counter, defaultdict
from io import BytesIO

import numpy as np
import pymupdf as pdf
from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image, ImageColor

from canvas import FONTS, measure, vertices
from canvas import font_key as key
from preflight import check_rgb

A4 = (210 * 72 / 25.4, 297 * 72 / 25.4)


def pdf_name(which):
    role, weight = which
    return f"Proof{role.title()}-{weight}"


def subset_face(which, text):
    role, weight = which
    with TTFont(FONTS[role][0], recalcTimestamp=False) as font:
        # Reduce the CJK repertoire before pinning the variable axes.
        cutter = subset.Subsetter(
            options=subset.Options(layout_features=[], recalc_timestamp=False)
        )
        cutter.populate(text=text)
        cutter.subset(font)
        axes = {axis.axisTag: axis.defaultValue for axis in font["fvar"].axes}
        instantiateVariableFont(font, axes | {"wght": weight}, inplace=True)
        for field in (1, 4, 6):
            font["name"].setName(pdf_name(which), field, 3, 1, 0x409)
        stream = BytesIO()
        font.save(stream)
        return stream.getvalue()


def write(board, path, dimensions):
    collect = defaultdict(str)
    for node in board["children"]:
        if node["type"] == "text":
            collect[key(node)] += node["content"]
    sx = dimensions[0] / board["width"]
    sy = dimensions[1] / board["height"]
    with pdf.open() as doc:
        page = doc.new_page(width=dimensions[0], height=dimensions[1])
        handles = {}
        for i, (font, text) in enumerate(collect.items()):
            handles[font] = f"Face{i}"
            page.insert_font(fontname=handles[font], fontbuffer=subset_face(font, text))
        # Paint the frame itself so unprinted areas match the identity paper.
        background = dict(board, type="rectangle")
        for node in [background, *reversed(board["children"])]:
            (paint,) = node["fill"]
            if paint["type"] != "solid":
                raise ValueError("Unsupported PDF paint")
            ink = tuple(c / 255 for c in ImageColor.getrgb(paint["color"]))
            x, y = node["x"] * sx, node["y"] * sy
            if node["type"] == "rectangle":
                page.draw_rect(
                    pdf.Rect(x, y, x + node["width"] * sx, y + node["height"] * sy),
                    color=None,
                    fill=ink,
                )
            elif node["type"] == "path":
                page.draw_polyline(
                    [(x * sx, y * sy) for x, y in vertices(node)],
                    color=None,
                    fill=ink,
                    closePath=True,
                )
            elif node["type"] == "text":
                size = node["fontSize"] * sy
                if node.get("textAlign") == "center":
                    advance = measure(node["content"], node["fontSize"], key(node))
                    x += (node["width"] - advance) * sx / 2
                page.insert_text(
                    (x, y + size * 0.955),
                    node["content"],
                    fontname=handles[key(node)],
                    fontsize=size,
                    color=ink,
                )
            else:
                raise ValueError("Unsupported PDF layer")
        doc.save(path, garbage=4, deflate=True, no_new_id=True)


def characters(text):
    return "".join(text.split())


def verify(board, path, proof, dimensions):
    labels = [node for node in board["children"] if node["type"] == "text"]
    expected = {pdf_name(key(n)) for n in labels}
    with pdf.open(path) as doc:
        if doc.page_count != 1:
            raise ValueError("Expected one PDF page")
        page = doc[0]
        shapes = 1 + len(board["children"]) - len(labels)
        if page.get_image_info() or len(page.get_drawings()) != shapes:
            raise ValueError(
                "Expected one vector drawing per frame or non-text layer and no raster images"
            )
        fonts = set()
        for xref, _, _, _, _, _ in page.get_fonts():
            data = doc.extract_font(xref)[-1]
            if not data:
                raise ValueError("Unembedded font")
            with TTFont(BytesIO(data)) as embedded:
                fonts.add(embedded["name"].getDebugName(6))
        if fonts != expected:
            raise ValueError(f"Unexpected PDF font substitution: {fonts} vs {expected}")
        size = [page.rect.width, page.rect.height]
        if any(abs(a - b) > 0.01 for a, b in zip(size, dimensions, strict=True)):
            raise ValueError("Wrong print dimensions")
        actual = characters(page.get_text())
        wanted = [characters(n["content"]) for n in labels]
        if any(s not in actual for s in wanted) or Counter(actual) != Counter(
            "".join(wanted)
        ):
            raise ValueError(
                f"PDF text mismatch: {[s for s in wanted if s not in actual]}"
            )
        rendered = Counter()
        for run in page.get_texttrace():
            for code, gid, _, _ in run["chars"]:
                if gid == 0:
                    raise ValueError("Missing PDF glyph")
                if not chr(code).isspace():
                    rendered[run["font"], chr(code)] += 1
        intended = Counter(
            (pdf_name(key(n)), char)
            for n in labels
            for char in characters(n["content"])
        )
        if rendered != intended:
            raise ValueError("PDF glyphs were painted with the wrong face")
        pix = page.get_pixmap(
            matrix=pdf.Matrix(board["width"] / size[0], board["height"] / size[1])
        )
        pix.save(proof)
    with Image.open(proof) as raster, Image.open(path.with_suffix(".png")) as png:
        checked = check_rgb(raster)
        diff = np.abs(
            np.asarray(raster.resize(png.size), dtype=np.int16)
            - np.asarray(png.convert("RGB"), dtype=np.int16)
        )
    if diff.mean() > 6:
        raise ValueError(f"PDF / PNG proof divergence: {diff.mean()}")
    return {
        "pages": 1,
        "vectorDrawings": shapes,
        "rasterImages": 0,
        "pagePoints": [round(v, 3) for v in size],
        "embedded": sorted(fonts),
        "nonspaceCharacters": len(actual),
        "textLayers": len(labels),
        "missingGlyphs": 0,
        "markCount": 0,
        "proofMeanAbsError": round(float(diff.mean()), 4),
        "acidLimePixels": checked,
    }


def publish(board, path, proof):
    if any(n["id"] in {"watermark", "signature", "byline"} for n in board["children"]):
        raise ValueError("Client signatures are disabled")
    dimensions = A4 if board["width"] == 1240 else (960, 540)
    write(board, path, dimensions)
    return verify(board, path, proof, dimensions)
