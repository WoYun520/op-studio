"""Draw a small studio still life for a repeatable on-device smoke test."""

from pathlib import Path

import numpy as np
from PIL import Image


def still_life():
    """Shade a red enamel mug, its rim, inset and handle, without asset files."""
    y, x = np.mgrid[:900, :1280].astype(np.float32)
    dx = x - 805

    def color(rgb, light):
        return np.array(rgb, dtype=np.float32) * light[..., None]

    def ellipse(cx, cy, rx, ry):
        return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2

    wall = color([183, 206, 212], 1.07 - x / 6200 - y / 5600)
    table = color([232, 219, 193], 1.08 - x / 7200)
    shadow = 0.22 * np.exp(-ellipse(907, 723, 268, 56)) + 0.46 * np.exp(
        -ellipse(816, 708, 170, 24)
    )
    pixels = np.where((y < 574)[..., None], wall, table * (1 - shadow[..., None]))

    def paint(mask, rgb, light=1):
        pixels[mask] = (
            color(rgb, np.asarray(light, dtype=np.float32))[mask]
            if np.ndim(light)
            else np.array(rgb) * light
        )

    handle = np.sqrt(ellipse(1000, 488, 140, 127))
    shine = np.cos((handle - 0.8) * 9) * 0.25 + 0.67 + (480 - y) / 1300
    paint((handle >= 0.62) & (handle <= 1), [213, 51, 27], shine)
    border = ellipse(805, 327, 221, 65)
    body = ((y >= 327) & (y < 662) & (abs(dx) < 221 - 0.035 * (y - 327))) | (
        ellipse(805, 662, 209, 64) < 1
    )
    light = 0.61 + 0.48 * np.sqrt(np.maximum(0, 1 - (dx / 221) ** 2)) - dx / 800
    light *= 1 - 0.28 * np.clip((y - 660) / 69, 0, 1)
    paint(body, [223, 54, 26], light)
    reflection = 0.37 * np.exp(-(((dx + 144) / 14) ** 2) - ((y - 504) / 148) ** 4)
    pixels += (reflection * body)[..., None] * [62, 136, 156]
    paint(border < 1, [245, 225, 195])
    paint(ellipse(805, 326, 209, 54) < 1, [176, 85, 59], 0.9 + dx / 730)
    paint(
        (ellipse(805, 326, 209, 54) < 1) & (ellipse(807, 367, 210, 56) < 1),
        [68, 31, 23],
        1 + dx / 840,
    )
    return Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    still_life().save(parser.parse_args().path, format="PNG")
