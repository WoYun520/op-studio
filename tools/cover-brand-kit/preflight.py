"""Policy, composition, metadata and color checks for local proofs."""

import json
import re
import unicodedata
from itertools import combinations
from pathlib import Path

import numpy as np
from PIL import ImageColor

from canvas import HERE, font_key, measure, vertices

DEFAULT = json.loads((HERE / "policy.json").read_bytes())


def normalize(line):
    return "".join(unicodedata.normalize("NFKC", line).casefold().split())


def load_policy(path=None):
    rules = DEFAULT.copy()
    if path is not None:
        changes = json.loads(Path(path).read_bytes())
        if not isinstance(changes, dict) or changes.keys() - rules.keys():
            raise ValueError("Unknown policy category")
        rules.update(changes)
    for terms in rules.values():
        if not isinstance(terms, list) or not all(
            isinstance(t, str) and normalize(t) for t in terms
        ):
            raise ValueError("Expected a list of nonempty terms")
    return rules


def strings(obj):
    if isinstance(obj, str):
        yield obj
    if isinstance(obj, dict):
        for value in obj.values():
            yield from strings(value)
    if isinstance(obj, (list, tuple)):
        for value in obj:
            yield from strings(value)


def copy_policy_lint(copy, rules):
    for value in strings(copy):
        line = normalize(value)
        for name, terms in rules.items():
            if any(normalize(t) in line for t in terms):
                raise ValueError(f"Copy policy violation in {name}")


def signature_for(row, watermark="none", signature=""):
    if watermark == "none" and signature == "":
        return ""
    if row["canvas"].startswith("client-"):
        raise ValueError("Client boards forbid signatures and watermarks")
    if (
        watermark != "custom"
        or not signature.strip()
        or not signature.isprintable()
        or len(signature) > 24
    ):
        raise ValueError("Use custom with one short signature")
    return signature


def luminance(rgb):
    def channel(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    return sum(
        channel(v) * w for v, w in zip(rgb, (0.2126, 0.7152, 0.0722), strict=True)
    )


def check_rgb(rgb):
    # HSV hue 63–90 degrees, saturation >= 65%, value >= 224.
    r, g, b = np.asarray(rgb, dtype=np.int16).reshape(-1, 3).T
    count = np.count_nonzero(
        (g >= 224)
        & (20 * b <= 7 * g)
        & (g - b <= 20 * (g - r))
        & (20 * (g - r) <= 10 * (g - b))
    )
    if count:
        raise ValueError(f"Found {count} fluorescent yellow-green pixels")
    return int(count)


def bounds(n):
    return (n["x"], n["y"], n["x"] + n["width"], n["y"] + n["height"])


def text_geometry(row, texts):
    w, h = row["size"]
    for n in texts:
        tag = n["id"]
        fs = n["fontSize"]
        left, top, right, bottom = bounds(n)
        if min(left / w, top / h, 1 - right / w, 1 - bottom / h) < 0.05 - 1e-9:
            raise ValueError(f"Unsafe crop at {tag}")
        if (
            row["canvas"] == "wechat-banner-235x1"
            and tag != "watermark"
            and (left < (w - h) / 2 + 20 or right > (w + h) / 2 - 20)
        ):
            raise ValueError(f"Unsafe square preview at {tag}")
        width = measure(n["content"], fs, font_key(n))
        if width > n["width"] or n["height"] < fs * 1.15 or fs < 18:
            raise ValueError(f"Overflow, clipping or tiny type at {tag}")
    for a, b in combinations(texts, 2):
        x, y, r, d = bounds(a)
        l, t, u, v = bounds(b)
        if x < u and l < r and y < v and t < d:
            raise ValueError(f"Overlapping text boxes: {a['id']} / {b['id']}")


def cover_copy_lint(row, brief, doc, signature, rules):
    (board,) = doc["children"]
    nodes = board["children"]
    if board["id"] != row["id"] or [board["width"], board["height"]] != row["size"]:
        raise ValueError("Invalid board")
    if len({n["id"] for n in nodes}) != len(nodes):
        raise ValueError("Duplicate layers")
    texts = [n for n in nodes if n["type"] == "text"]
    copy_policy_lint([brief, [n["content"] for n in texts]], rules)
    marks = [
        n.get("content")
        for n in nodes
        if any(
            normalize(n[k]) in ("signature", "watermark", "byline", "署名", "水印")
            for k in ("id", "name")
        )
    ]
    if marks != ([signature] if signature else []) or (
        marks and row["canvas"].startswith("client-")
    ):
        raise ValueError("Unexpected signature")
    for n in [board, *nodes]:
        if (
            not n.get("visible", True)
            or n.get("opacity", 1) != 1
            or (n is not board and n.get("children"))
        ):
            raise ValueError("Hidden or nested content")
        if n["type"] == "path":
            vertices(n)
        (paint,) = n["fill"]
        for part in (paint, *paint.get("stops", [])):
            if "color" in part:
                if not re.fullmatch("#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?", part["color"]):
                    raise ValueError("Expected a hex color")
                check_rgb(ImageColor.getrgb(part["color"][:7]))
    text_geometry(row, texts)
    evidence = brief["evidence"]
    allowed = {
        "x-cover-5x2": {"editorial", "example", "untested"},
        "wechat-banner-235x1": {"editorial", "example", "untested"},
        "card-3x4": {"example", "untested", "verified"},
        "card-4x3": {"edit-test"},
        "client-proposal": {"example", "verified", "untested"},
        "client-brand": {"example", "verified"},
    }
    if evidence not in allowed[row["canvas"]] or (
        evidence == "verified" and not brief.get("source", "").strip()
    ):
        raise ValueError("Invalid evidence or missing source")
    required = {"example": "示例", "untested": "未实测"}.get(evidence)
    if required and not any(
        n["id"] == "disclosure" and required in n["content"] for n in texts
    ):
        raise ValueError("Missing disclosure")
