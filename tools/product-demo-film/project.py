"""Build an offline player from a local, data-only edit manifest."""

import base64
import hashlib
import io
import json
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
SAMPLE = HERE / "sample.json"
FORMATS = {"16x9": (1920, 1080, 1980), "9x16": (1080, 1920, 1080)}
VIEWS = {"overview", "add", "order", "trace", "share", "close", "screen"}


def text(value, limit, lines=1):
    if not isinstance(value, str):
        raise TypeError("Expected text")
    parts = value.split("\n")
    if len(parts) > lines or any(
        not s.isprintable() or not s.strip() or len(s) > limit for s in parts
    ):
        raise ValueError(f"Use up to {lines} lines of {limit} characters")
    return value


def screen(folder, name):
    """Only explicitly listed, local PNGs within the manifest directory."""
    path = (folder / text(name, 180)).resolve(strict=True)
    if (
        not path.is_relative_to(folder)
        or path.suffix.lower() != ".png"
        or path.stat().st_size > 12_000_000
    ):
        raise ValueError("Use a local PNG under 12 MB")
    data = path.read_bytes()
    with Image.open(io.BytesIO(data)) as im:
        if (
            im.format != "PNG"
            or im.width * im.height > 16000000
            or im.getexif()
            or im.is_animated
        ):
            raise ValueError("Expected a still PNG without EXIF")
        im.load()
        # Strip ancillary chunks from user-provided screen captures.
        clean = io.BytesIO()
        pixels = im.convert("RGBA")
        pixels.info.clear()
        pixels.save(clean, format="PNG")
    return clean.getvalue()


def compile_edit(path, aspect):
    path = path.resolve(strict=True)
    source = json.loads(path.read_bytes())
    if set(source) != {"product", "trip", "stops", "scenes"}:
        raise ValueError("Unknown or missing manifest fields")
    width, height, count = FORMATS[aspect]
    if not isinstance(source["stops"], list) or len(source["stops"]) != 4:
        raise ValueError("Provide four place names")
    plan = {
        "product": text(source["product"], 24),
        "trip": text(source["trip"], 22),
        "stops": [text(s, 18) for s in source["stops"]],
        "aspect": aspect,
        "width": width,
        "height": height,
        "frames": count,
        "fps": 60,
        "watermark": "none",
        "scenes": [],
    }
    if not isinstance(source["scenes"], list) or not 1 <= len(source["scenes"]) <= 32:
        raise ValueError("Provide one to 32 scenes")
    start = 0
    images = {}
    for scene in source["scenes"]:
        view = scene.get("view")
        keys = {"view", "title", "detail", "frames"}
        if view == "screen":
            keys.add("png")
        if view not in VIEWS or set(scene) != keys:
            raise ValueError("Unknown view or unexpected scene fields")
        pair = scene["frames"]
        if (
            not isinstance(pair, list)
            or len(pair) != 2
            or any(type(f) is not int or f < 60 for f in pair)
        ):
            raise ValueError("Give landscape and portrait frame counts of at least 60")
        length = pair[aspect == "9x16"]
        row = {
            "view": view,
            "title": text(scene["title"], 26, 2),
            "detail": text(scene["detail"], 60),
            "start": start,
            "frames": length,
        }
        if view == "screen":
            if (
                not isinstance(scene["png"], dict)
                or set(scene["png"]) != FORMATS.keys()
            ):
                raise ValueError("Supply a PNG per aspect")
            data = screen(path.parent, scene["png"][aspect])
            digest = hashlib.sha256(data).hexdigest()
            images[digest] = "data:image/png;base64," + base64.b64encode(data).decode(
                "ascii"
            )
            row["image"] = digest
        plan["scenes"].append(row)
        start += length
    if start != count:
        raise ValueError(f"{aspect} requires exactly {count} frames")
    return plan, images


def build(path, aspect, out):
    plan, images = compile_edit(path, aspect)
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError("Choose an empty directory per aspect")
    (out / "timeline.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2) + "\n"
    )
    body = json.dumps(plan | {"images": images}, ensure_ascii=True).replace(
        "<", "\\u003c"
    )
    scripts = "\n".join((HERE / name).read_text() for name in ["map.js", "stage.js"])
    html = (
        """<!doctype html><html lang="en"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Product preview</title>
<style>body{margin:0;display:grid;place-items:center;background:#111;height:100dvh}
canvas{max-height:100dvh;max-width:100%;display:block}</style>
<canvas aria-label="Product demonstration"></canvas><script>
'use strict';
const edit = """
        + body
        + ";\n"
        + scripts
        + "\n</script></html>\n"
    )
    (out / "film.html").write_text(html)
    return plan
