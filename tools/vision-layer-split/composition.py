"""Four registered RGBA files with a live, editable title in the .op document."""

import json
import os
from base64 import b64encode

from PIL import Image, ImageDraw, ImageFont

from planes import INK, backdrop, cutout, depth, safe_zone

FILES = (
    "01-backdrop.png",
    "02-midground-depth.png",
    "03-title.png",
    "04-subject-rgba.png",
)
PREVIEW = "composite-preview.png"


def font_for(title, path=None):
    chosen = path or os.getenv("VISION_FONT")
    if chosen:
        try:
            return ImageFont.truetype(str(chosen), 100)
        except OSError as exc:
            raise ValueError("Cannot open --font or VISION_FONT") from exc
    candidates = (
        ("Didot.ttc", "Georgia.ttf", "DejaVuSans.ttf", "Arial.ttf")
        if title.isascii()
        else ("Hiragino Sans GB.ttc", "NotoSansCJK-Regular.ttc", "msyh.ttc")
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, 100)
        except OSError:
            continue
    if title.isascii():
        return ImageFont.load_default(size=100)
    raise ValueError("Set --font or VISION_FONT to a font supporting your title")


def label(size, zone, title, path):
    x, y, w, h = zone
    face = font_for(title, path)
    family = face.getname()[0]
    fs = int(min(0.63 * h, 90 * w / max(1, face.getlength(title))))
    while fs >= 16:
        font = face.font_variant(size=fs)
        left, top, right, bottom = font.getbbox(title)
        if right - left <= w and bottom - top <= h:
            break
        fs -= 1
    else:
        raise ValueError("Title is too long for the safe zone")
    layer = Image.new("RGBA", size)
    origin = (x + (w - right - left) // 2, y + (h - bottom - top) // 2)
    ImageDraw.Draw(layer).text(origin, title, font=font, fill=INK)
    box = layer.getbbox()
    if not box or box[0] < x or box[1] < y or box[2] > x + w or box[3] > y + h:
        raise ValueError("Title ink is outside its safe zone")
    node = {
        "id": "title",
        "name": "Headline",
        "type": "text",
        "content": title,
        "x": x,
        "y": y,
        "width": w,
        "height": h,
        "fontSize": fs,
        "fontFamily": family,
        "fontWeight": 400,
        "textAlign": "center",
        "textAlignVertical": "middle",
        "textGrowth": "fixed-width-height",
        "lineHeight": 1.15,
        "fill": [{"type": "solid", "color": INK}],
    }
    return layer, node


def write_doc(stage, size, headline):
    width, height = size
    children = []
    for i, name in enumerate(FILES, 1):
        if i == 3:
            children.append(headline)
            continue
        uri = "data:image/png;base64," + b64encode((stage / name).read_bytes()).decode(
            "ascii"
        )
        children.append(
            {
                "type": "rectangle",
                "id": f"plane-{i}",
                "name": name,
                "x": 0,
                "y": 0,
                "width": width,
                "height": height,
                "fill": [{"type": "image", "mode": "fill", "url": uri}],
            }
        )
    board = {
        "id": "hero",
        "name": "Editorial cover",
        "type": "frame",
        "x": 0,
        "y": 0,
        "layout": "none",
        "width": width,
        "height": height,
        "children": children[::-1],
    }
    (stage / "layers.op").write_text(
        json.dumps({"version": "1.1", "children": [board]}, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def compose(image, mask, title, stage, font=None):
    fg, bbox, stats = cutout(image, mask)
    alpha = fg.getchannel("A")
    zone = safe_zone(alpha)
    bg = backdrop(image, alpha)
    veil, contrast = depth(bg, fg, zone)
    words, headline = label(image.size, zone, title, font)
    layers = [bg.convert("RGBA"), veil, words, fg]
    preview = Image.new("RGBA", image.size)
    for name, layer in zip(FILES, layers, strict=True):
        layer.save(stage / name)
        preview.alpha_composite(layer)
    preview.save(stage / PREVIEW)
    write_doc(stage, image.size, headline)
    return {
        "bbox": bbox,
        "safeTextZone": zone,
        "alpha": stats,
        "contrast": contrast,
        "typography": {
            "title": title,
            "font": headline["fontFamily"],
            "fontSize": headline["fontSize"],
        },
        "layers": list(FILES),
    }
