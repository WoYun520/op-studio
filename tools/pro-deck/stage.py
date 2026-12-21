"""Draw the 4K backplates locally. Keep every label and data mark in the native foreground."""

from math import cos, pi, sin

from PIL import Image, ImageDraw

from layout import H, W

S = 4
INK = "#102536"
ACCENT = "#D9381E"


def describe(page):
    slide = page.slide
    spec = {"layout": slide["layout"], "margin": page.margin, "split": page.split}
    if "photo" in slide:
        spec.update(
            motif=page.deck["photos"][slide["photo"]]["motif"],
            focalX=slide.get("stage", {}).get("focalX", 0.5),
        )
    for item in page.items:
        if item.kind == "table" and not item.data["finance"]:
            table = item.data["table"]
            if "focus" in table:
                widths, j = table["widths"], table["focus"]
                spec["focus"] = [
                    item.x + sum(widths[:j]) * item.w,
                    item.y,
                    widths[j] * item.w,
                    item.h,
                ]
        if item.kind == "chart":
            spec.setdefault("plots", []).append([item.x, item.y, item.w, item.h])
        if item.kind == "module":
            spec.setdefault("nodes", []).append([item.x, item.y, item.w, item.h])
        if item.kind == "phase":
            spec.setdefault("rails", []).append([item.y, item.h])
        if item.name == "Quarter":
            spec.setdefault("quarters", []).append([item.x, item.w])
        if item.name == "Exercise":
            spec.setdefault("steps", []).append([item.x, item.y])
    return spec


def artwork(width, motif, focus):
    """Construct three paper studies from concentric rings and alternating folds."""
    h = H * S
    art = Image.new("RGB", (width, h), INK)
    draw = ImageDraw.Draw(art)
    x = width * (0.38 + 0.24 * focus)
    if motif == "orbit":
        for i in range(48, 0, -1):
            r = h * i / 66
            u = x + cos(i * 0.18) * h * 0.062
            y = h * (0.5 + sin(i * 0.18) * 0.047)
            shade = ACCENT if i < 10 else ("#EFDAC1" if i % 2 else INK)
            draw.ellipse((u - r, y - r, u + r, y + r), shade)
    elif motif == "ribbon":
        draw.ellipse((x - h * 0.3, h * 0.16, x + h * 0.3, h * 0.76), ACCENT)
        for i in range(56):
            angle = i * pi / 55
            u = x + cos(angle) * h * 0.47
            v = h * (0.76 - 0.21 * sin(2 * angle))
            draw.polygon(
                [(u, h), (u, v), (u - h * 0.18, v - h * 0.28), (u + h * 0.02, v)],
                fill=(9 + 3 * i, 39 + 3 * i, 62 + 3 * i),
                outline="#F9E6C9",
                width=3,
            )
    else:
        for i in range(-6, 7):
            u = x + i * h / 7
            y = h * (0.35 + abs(i) / 14)
            for side, color in [(-1, "#A3BFCC"), (1, "#F8EAD7")]:
                if i == 0 and side == 1:
                    color = ACCENT
                draw.polygon(
                    [
                        (u, y),
                        (u, h),
                        (u + side * h / 14, h),
                        (u + side * h / 14, y + h / 8),
                    ],
                    fill=color,
                )
    return art


def paint(spec):
    plate = Image.new("RGB", (W * S, H * S), "#FDFDFB")
    draw = ImageDraw.Draw(plate)

    def box(x, y, w, h, color):
        draw.rectangle(
            (
                round(x * S),
                round(y * S),
                round((x + w) * S) - 1,
                round((y + h) * S) - 1,
            ),
            color,
        )

    layout, split = spec["layout"], spec["split"]
    box(spec["margin"], 0, 32, 3, ACCENT)
    if "motif" in spec:
        left = layout == "case-study-photo"
        image = artwork(
            round((split if left else W - split) * S), spec["motif"], spec["focalX"]
        )
        plate.paste(image, (0 if left else plate.width - image.width, 0))
    if layout in ("exec-summary-kpi", "two-col-playbook"):
        box(0, 0, split, H, INK)
    if layout == "financial-table":
        box(split, 0, W - split, H, INK)
    if "focus" in spec:
        box(*spec["focus"], "#FFE8D7")
    for kind in ("plots", "nodes"):
        for x, y, w, h in spec.get(kind, []):
            box(x, y + 2, w, h, "#D6E1E7")
            box(x, y, w, h, "#F1F5F7")
    for i, (x, y) in enumerate(spec.get("steps", [])):
        for j in range(i + 1):
            box(x - 139 + 25 * j, y - 37, 17, 79, ACCENT if i == j else "#D5E0E4")
    for y, h in spec.get("rails", []):
        for x, w in spec["quarters"]:
            box(x + 1, y, w - 2, h, "#E7EDF1")
    return plate


def render_plates(pages, target):
    target.mkdir(exist_ok=True, parents=True)
    for i, page in enumerate(pages, 1):
        page.plate = target / f"plate-{i:02}.png"
        paint(describe(page)).save(page.plate, compress_level=3)
