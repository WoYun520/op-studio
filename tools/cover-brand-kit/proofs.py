"""Render the small, explicit subset of board primitives used by these masters."""

from io import BytesIO

import numpy as np
from PIL import Image, ImageColor, ImageDraw

from canvas import font_key, image_bytes, metrics, vertices
from preflight import check_rgb


def render(board):
    im = Image.new("RGB", (board["width"], board["height"]), board["fill"][0]["color"])
    draw = ImageDraw.Draw(im)
    for n in reversed(board["children"]):
        x, y, w, h = (n[k] for k in ("x", "y", "width", "height"))
        box = (x, y, x + w - 1, y + max(h - 1, 0))
        (paint,) = n["fill"]
        color = paint.get("color")
        if paint["type"] == "image":
            with Image.open(BytesIO(image_bytes(paint["url"]))) as raw:
                crop = raw.convert("RGBA").resize((w, h), Image.Resampling.LANCZOS)
                im.paste(crop, (x, y), crop)
        elif paint["type"] == "linear_gradient":
            stops = paint["stops"]
            colors = np.array([ImageColor.getrgb(s["color"]) for s in stops])
            positions = [s["offset"] for s in stops]
            line = np.stack(
                [np.interp(np.linspace(0, 1, w), positions, c) for c in colors.T],
                axis=1,
            )
            shade = Image.fromarray(line.astype("uint8")[None, :, :]).resize((w, h))
            im.paste(shade, (x, y), shade)
        elif n["type"] == "text":
            font = metrics(font_key(n), n["fontSize"])
            if n["textAlign"] == "center":
                x += (w - font.getlength(n["content"])) / 2
            draw.text(
                (x, y + n["fontSize"] * 0.955),
                n["content"],
                font=font,
                fill=color,
                anchor="ls",
            )
        elif n["type"] == "path":
            draw.polygon(vertices(n), fill=color)
        elif n["type"] == "rectangle":
            draw.rectangle(box, fill=color)
        elif n["type"] == "ellipse":
            draw.ellipse(box, fill=color)
        else:
            raise ValueError("Unsupported layer")
    check_rgb(im)
    return im
