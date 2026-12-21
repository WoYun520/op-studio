"""Editable layers in native board coordinates. Paint from back to front."""

import io
import json
import math
import os
import re
from base64 import b64decode
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

from fontTools.ttLib import TTFont
from PIL import Image, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MASTERS = {m["id"]: m for m in json.loads((HERE / "collection.json").read_bytes())}
SOURCES = json.loads((HERE / "sources.json").read_bytes())
DEFAULTS = {
    "latin": ROOT / "crates/op-host-desktop/assets/fonts/DMSans-VF.ttf",
    "cjk": ROOT / "packaging/shared/fonts/NotoSansSC-VF.ttf",
}
EN, ZH = "latin", "cjk"
FONTS = {}


def configure(latin=None, cjk=None):
    paths = {}
    for role, path in [(EN, latin), (ZH, cjk)]:
        file = Path(path or os.getenv(f"COVER_{role.upper()}_FONT") or DEFAULTS[role])
        with TTFont(file, lazy=True) as face:
            if "glyf" not in face or face["OS/2"].fsType & 0x302:
                raise ValueError("Expected a subset-embeddable TrueType font")
            name = face["name"].getBestFamilyName()
            axes = face["fvar"].axes if "fvar" in face else []
            weights = [axis for axis in axes if axis.axisTag == "wght"]
            if not weights or weights[0].minValue > 400 or weights[0].maxValue < 700:
                raise ValueError("Expected variable weights covering 400–700")
            paths[role] = (file, name)
    FONTS.update(paths)
    metrics.cache_clear()
    cmap.cache_clear()


def font_key(node):
    role = EN if latin(node["content"]) else ZH
    if node["fontFamily"] != FONTS[role][1]:
        raise ValueError("Unexpected font family")
    return role, node["fontWeight"]


@lru_cache(maxsize=4)
def cmap(role):
    with TTFont(FONTS[role][0]) as font:
        return font.getBestCmap()


@lru_cache(maxsize=48)
def metrics(key, size=1000):
    role, weight = key
    path = FONTS[role][0]
    font = ImageFont.truetype(path, size)
    with TTFont(path, lazy=True) as face:
        axes = face["fvar"].axes
        font.set_variation_by_axes(
            [weight if a.axisTag == "wght" else a.defaultValue for a in axes]
        )
    return font


def latin(text):
    return all(c.isascii() or c in "¥·×÷" for c in text)


def measure(text, size, key):
    if (
        not text.strip()
        or not text.isprintable()
        or any(ord(c) not in cmap(key[0]) or c in "□�" for c in text)
    ):
        raise ValueError(f"Missing glyph or invalid line in {text!r}")
    return math.ceil(metrics(key).getlength(text) * size / 1000)


def fill(color):
    return [{"type": "solid", "color": color}]


def photo(slug):
    """Read only the registered crop, never arbitrary URLs or external paths."""
    if slug not in SOURCES:
        raise ValueError("Unregistered photograph")
    source = SOURCES[slug]
    sample = json.loads((HERE / "masters" / (source["master"] + ".op")).read_bytes())
    (node,) = [n for n in sample["children"][0]["children"] if n["id"] == slug]
    url = node["fill"][0]["url"]
    data = image_bytes(url)
    if (
        source["license"] != "CC0-1.0"
        or sha256(data).hexdigest() != source["embeddedSha256"]
    ):
        raise ValueError("Unverified embedded photo")
    with Image.open(io.BytesIO(data)) as im:
        if (
            im.getexif()
            or list(im.size) != source["embeddedSize"]
            or url.split(",")[0] != f"data:image/{im.format.lower()};base64"
        ):
            raise ValueError("Invalid crop or metadata")
        im.load()
    return url


def image_bytes(url):
    return b64decode(url.split(",", 1)[1], validate=True)


def vertices(node):
    """Read back the bounded, straight-sided shapes used on the print masters."""
    d = node.get("d", "")
    if not re.fullmatch(r"M[0-9]+ [0-9]+(?: L[0-9]+ [0-9]+){2,127} Z", d):
        raise ValueError("Expected a closed polygon with 3 to 128 vertices")
    points = [tuple(map(int, pair.split())) for pair in d[1:-2].split(" L")]
    for coords, side in zip(
        zip(*points, strict=True), ("width", "height"), strict=True
    ):
        if min(coords) != 0 or max(coords) != node[side] or not node[side]:
            raise ValueError("Polygon bounds must match its editable layer")
    return [(node["x"] + x, node["y"] + y) for x, y in points]


class Canvas:
    def __init__(self, identifier, size, color):
        self.width, self.height = size
        self.layers = []
        self.board = {
            "id": identifier,
            "name": identifier,
            "type": "frame",
            "layout": "none",
            "x": 0,
            "y": 0,
            "width": self.width,
            "height": self.height,
            "fill": fill(color),
            "clipContent": True,
        }

    def rect(self, key, x, y, w, h, color, *, kind="rectangle"):
        self.layers.append(
            {
                "type": kind,
                "id": key,
                "name": key,
                "x": x,
                "y": y,
                "width": w,
                "height": h,
                "fill": fill(color),
            }
        )

    def photo(self, key, x, y, w, h, url):
        self.rect(key, x, y, w, h, "#FFFFFF")
        self.layers[-1]["fill"] = [{"type": "image", "mode": "fill", "url": url}]

    def polygon(self, key, points, color):
        xs, ys = zip(*points, strict=True)
        x, y = min(xs), min(ys)
        self.rect(key, x, y, max(xs) - x, max(ys) - y, color, kind="path")
        local = [f"{a - x} {b - y}" for a, b in points]
        self.layers[-1]["d"] = "M" + " L".join(local) + " Z"
        vertices(self.layers[-1])

    def text(
        self,
        key,
        text,
        x,
        y,
        size,
        color,
        bold=False,
        align="left",
        role=None,
        *,
        weight=None,
    ):
        family = EN if latin(text) else ZH
        weight = weight if weight is not None else (700 if bold else 400)
        width = measure(text, size, (family, weight))
        x -= {"left": 0, "center": width // 2, "right": width}[align]
        padding = max(3, math.ceil(size * 0.07))
        align_ink = "left"
        # Give overhanging Latin ink (e.g. bold yen and A) room on both sides
        # without inserting whitespace into editable copy.
        if (
            family == EN
            and round(metrics((family, weight)).getbbox(text)[0] * size / 1000) < 0
        ):
            padding = max(padding, 2 * math.ceil(width * 0.04))
            x -= padding // 2
            align_ink = "center"
        self.layers.append(
            {
                "type": "text",
                "id": key,
                "name": role or key,
                "x": x,
                "y": y,
                "width": width + padding,
                "height": math.ceil(size * 1.25),
                "content": text,
                "fontFamily": FONTS[family][1],
                "fontSize": size,
                "fontWeight": weight,
                "textAlign": align_ink,
                "textGrowth": "fixed-width-height",
                "lineHeight": 1.15,
                "fill": fill(color),
            }
        )

    def doc(self):
        return {
            "version": "1.1",
            "children": [dict(self.board, children=self.layers[::-1])],
        }


def save(path, doc):
    path.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n")
