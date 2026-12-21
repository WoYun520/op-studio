"""Build edge-aware, pixel-aligned layers from an 8-bit coverage mask."""

import numpy as np
from PIL import Image, ImageFilter, ImageOps

INK = "#17232C"
MIST = "#FFFAF1"


def extend(rgb, known):
    """Push opaque samples up a pyramid, then pull interpolated colour into holes."""
    if min(rgb.size) <= 4:
        a = np.asarray(known, dtype=np.float32)
        color = np.asarray(rgb, dtype=np.float32)
        mean = (color * a[:, :, None]).sum(axis=(0, 1)) / max(1, a.sum())
        return Image.new("RGB", rgb.size, tuple(map(int, mean)))
    small = rgb.copy()
    small.putalpha(known)
    # RGBA resampling uses premultiplied colour, so excluded samples have zero weight.
    small = small.resize(tuple(v // 2 for v in rgb.size), Image.Resampling.BOX)
    lower = extend(small.convert("RGB"), small.getchannel("A"))
    fill = lower.resize(rgb.size, Image.Resampling.BILINEAR)
    return Image.composite(rgb, fill, known)


def cutout(image, mask):
    if image.mode != "RGB" or mask.mode != "L" or image.size != mask.size:
        raise ValueError("Expected an aligned RGB image and an L mask")
    # Remove low-level confidence noise. Preserve the fractional edge ramp.
    alpha = mask.point(lambda a: max(0, min(255, round((a - 4) * 255 / 247))))
    histogram = alpha.histogram()
    if (
        not histogram[0]
        or not histogram[255]
        or sum(histogram[128:]) < 0.002 * mask.width * mask.height
    ):
        raise ValueError("No separable foreground")
    bbox = alpha.getbbox()
    foreground = image.copy()
    interior = alpha.point(lambda v: 255 if v > 230 else 0)
    # Borrow colour from the interior along partially transparent edges only.
    partial = alpha.point(lambda a: 0 if a in (0, 255) else min(160, 255 - a))
    clean = extend(image, interior)
    foreground.paste(clean, mask=partial)
    # Clear color outside the cutout so invisible samples cannot disclose the source.
    foreground.paste((0, 0, 0), mask=alpha.point(lambda v: 255 if v == 0 else 0))
    foreground.putalpha(alpha)
    pixels = mask.width * mask.height
    stats = {
        "transparent": histogram[0],
        "opaque": histogram[255],
        "partial": sum(histogram[1:255]),
        "pixels": pixels,
        "mean": round(sum(i * v for i, v in enumerate(histogram)) / (255 * pixels), 6),
    }
    x, y, right, bottom = bbox
    return foreground, [x, y, right - x, bottom - y], stats


def backdrop(image, alpha):
    # Replace the silhouette *before* defocus. Blurring the source leaves a ghost.
    small = ImageOps.contain(image, (768, 768))
    exclusion = alpha.resize(small.size, Image.Resampling.BOX).point(
        lambda a: 255 if a else 0
    )
    # Bridge internal holes (glass, lattice) and mask remnants at the silhouette.
    pixels = np.asarray(exclusion)
    left = np.maximum.accumulate(pixels, axis=1)
    right = np.maximum.accumulate(pixels[:, ::-1], axis=1)[:, ::-1]
    exclusion = Image.fromarray(np.minimum(left, right))
    blurred = exclusion.filter(ImageFilter.GaussianBlur(min(small.size) * 0.035))
    exclusion = blurred.point(lambda a: 255 if a > 1 else 0)
    known = ImageOps.invert(exclusion)
    if not known.getbbox():
        raise ValueError("Too little background to extrapolate")
    # A broad median suppresses isolated debris like spilled grounds or dust.
    clean = (
        small.resize(tuple(max(1, v // 3) for v in small.size))
        .filter(ImageFilter.MedianFilter(9))
        .resize(small.size)
    )
    # Span the cutout between visible samples on the same scanline. A table edge
    # should cross behind a cup rather than bend around its former silhouette.
    plate_rgb = np.array(extend(clean, known))
    source = np.asarray(clean)
    columns = np.arange(small.width)
    for y, line in enumerate(np.asarray(known)):
        visible = np.flatnonzero(line)
        if visible.size:
            for channel in range(3):
                plate_rgb[y, :, channel] = np.interp(
                    columns, visible, source[y, visible, channel]
                )
    plate = Image.fromarray(plate_rgb).filter(
        ImageFilter.GaussianBlur(min(small.size) * 0.048)
    )
    return plate.resize(image.size, Image.Resampling.BICUBIC)


def safe_zone(alpha):
    """Find a generous, padded label rectangle with no foreground intersection."""
    w, h = alpha.size
    cell = max(2, min(w, h) // 52)
    rows, cols = h // cell, w // cell
    if min(rows, cols) < 12:
        raise ValueError("Image too small for a title")
    occupied = (
        np.asarray(alpha)[: rows * cell, : cols * cell]
        .reshape(rows, cell, cols, cell)
        .max(axis=(1, 3))
        > 0
    )
    best, result = 0, None
    for top in range(1, rows - 6):
        blocked = np.zeros(cols, dtype=bool)
        for end in range(top, rows - 1):
            blocked |= occupied[end]
            if end - top < 5:
                continue
            edges = np.flatnonzero(np.diff(np.r_[True, blocked[1:-1], True])) + 1
            for left, right in edges.reshape(-1, 2):
                width = (right - left - 2) * cell
                height = (end - top - 1) * cell
                if width < w * 0.14 or height < h * 0.09:
                    continue
                score = min(width / 3.3, height) + 0.03 * width
                if score > best:
                    best = score
                    result = [
                        int(v)
                        for v in ((left + 1) * cell, (top + 1) * cell, width, height)
                    ]
    if result is None:
        raise ValueError("No unobstructed text zone. Choose a wider crop.")
    return result


def luminance(rgb):
    channel = np.asarray(rgb, dtype=np.float32) / 255
    linear = np.where(
        channel <= 0.04045, channel / 12.92, ((channel + 0.055) / 1.055) ** 2.4
    )
    return linear @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)


def depth(plate, subject, zone):
    x, y, w, h = zone
    if (
        plate.size != subject.size
        or min(x, y) < 0
        or min(w, h) <= 0
        or x + w > plate.width
        or y + h > plate.height
    ):
        raise ValueError("Zone is outside the registered layers")
    # Smooth feather outside the safe rectangle, flat minimum coverage inside.
    u = np.arange(plate.width, dtype=np.float32)
    v = np.arange(plate.height, dtype=np.float32)
    dx = np.maximum(0, np.maximum(x - u, u - x - w))
    dy = np.maximum(0, np.maximum(y - v, v - y - h))
    distance = dx**2 + dy[:, None] ** 2
    falloff = np.exp(-distance / (0.24 * min(plate.size)) ** 2)
    bounds = (x, y, x + w, y + h)
    foreground = subject.crop(bounds)
    if foreground.getchannel("A").getbbox():
        raise ValueError("Text zone intersects subject")
    ink = float(luminance(Image.new("RGB", (1, 1), INK))[0, 0])
    base = plate.crop(bounds)
    for strength in range(75, 231, 12):
        blended = Image.blend(base, Image.new("RGB", base.size, MIST), strength / 255)
        ratio = (float(luminance(blended).min()) + 0.05) / (ink + 0.05)
        if ratio >= 4.6:
            break
    else:
        raise ValueError("Unable to reach WCAG 4.5:1")
    veil = Image.new("RGBA", plate.size, MIST)
    veil.putalpha(Image.fromarray((falloff * strength).round().astype("uint8")))
    # Measure the actual rounded sRGB composite at every pixel, before live type.
    pixels = Image.alpha_composite(base.convert("RGBA"), veil.crop(bounds)).convert(
        "RGB"
    )
    ratio = (float(luminance(pixels).min()) + 0.05) / (ink + 0.05)
    if ratio < 4.5:
        raise ValueError("Rounded composite failed contrast")
    return veil, {"text": INK, "minimum": round(ratio, 3), "threshold": 4.5}
