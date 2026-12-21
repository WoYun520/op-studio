"""Resolve a local font by filename, while keeping paths out of exported files."""

import os
import sys
from functools import lru_cache
from pathlib import Path

from PIL import ImageFont


def find(variable, *candidates):
    override = os.getenv(variable)
    for name in [override] if override else candidates:
        try:
            font = ImageFont.truetype(str(Path(name).expanduser()), 100)
            return font.path, font.getname()[0]
        except OSError as exc:
            if override:
                raise ValueError(f"Cannot read font specified by {variable}") from exc
    return None, None


latin_path, latin_name = find(
    "PRO_DECK_FONT", "HelveticaNeue.ttc", "Arial.ttf", "LiberationSans-Regular.ttf"
)
_, cjk_name = find(
    "PRO_DECK_CJK_FONT", "Hiragino Sans GB.ttc", "NotoSansCJK-Regular.ttc", "msyh.ttc"
)
FONT = latin_name or "Arial"
CJK = cjk_name or "Noto Sans CJK SC"
display_path, display_name = find("PRO_DECK_DISPLAY_FONT")
# Keep the measured Mac presets when present. An explicit font takes precedence for all looks.
use_presets = sys.platform == "darwin" and not (
    os.getenv("PRO_DECK_FONT") or display_path
)
serif_path, serif_name = find(
    "PRO_DECK_SERIF_FONT", *(["Bodoni 72.ttc"] if use_presets else [])
)
LIGHT_FACE = display_name or (
    "Helvetica Neue Light" if use_presets and FONT == "Helvetica Neue" else FONT
)
SERIF_FACE = serif_name or display_name or FONT
DISPLAY_FACE = display_name or FONT


@lru_cache
def metrics(family, bold, size):
    path = latin_path
    index = 0
    if family == SERIF_FACE and serif_path:
        path = serif_path
        if family == "Bodoni 72" and bold:
            index = 2
    elif family == display_name:
        path = display_path
    elif FONT == "Helvetica Neue":
        index = 7 if family == "Helvetica Neue Light" else int(bold)
    return ImageFont.truetype(path, size, index) if path else None
