"""Original geometric studies shared by the browser and the editable example."""

import json
from math import cos, pi, sin

INK, PAPER, RED, SKY, BLUE = "#142A38", "#FFF3D5", "#FA5B31", "#94D9E9", "#2862AD"


def svg(content, width=1920, height=1080):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">{content}</svg>\n'
    )


def circle(x, y, r, color):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>'


def rect(x, y, w, h, color):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>'


def ribbon():
    # A stack of folded strips. Each facet shares edges with its neighbor.
    items = [rect(0, 0, 1920, 1080, PAPER), circle(1260, 400, 296, RED)]
    for i in range(82):
        t = i / 81
        x = 160 + 20 * i
        y = round(515 + 204 * sin(2 * pi * t - 0.9))
        z = round(770 - 120 * cos(2 * pi * t))
        radius = round(155 * cos(pi * t))
        color = f"#{18 + i:02x}{47 + i:02x}{70 + 2 * i:02x}"
        items.append(
            f'<path d="M{x} {y}l{radius} -170L{x + 14} {z}l-14 135Z" fill="{color}" stroke="{PAPER}" stroke-width="2"/>'
        )
    return svg("".join(items))


def orbit():
    items = [rect(0, 0, 1920, 1080, INK)]
    for i in range(102):
        a = i * pi / 101
        color = SKY if i < 60 else PAPER
        items.append(
            f'<ellipse cx="{960 + int(470 * cos(a))}" cy="540" rx="354" ry="146" transform="rotate({i * 3.6:.1f} {960 + int(470 * cos(a))} 540)" fill="none" stroke="{color}" stroke-width="4"/>'
        )
    return svg("".join(items) + circle(960, 540, 144, RED))


def fan():
    items = [rect(0, 0, 1920, 1080, SKY)]
    for x, y, r, color in [
        (435, 725, 390, BLUE),
        (1290, 600, 500, PAPER),
        (985, 450, 320, RED),
    ]:
        for i in range(54):
            a = i * pi / 27
            px, py = round(x + r * cos(a)), round(y + r * sin(a))
            items.append(
                f'<path d="M{x} {y}Q{x + 110} {y - 165} {px} {py}" stroke="{color}" stroke-width="14" fill="none"/>'
            )
        items.append(circle(x, y, 45, INK))
    return svg("".join(items))


def seal():
    return svg(
        "".join(
            f'<ellipse cx="48" cy="48" rx="37" ry="11" transform="rotate({a} 48 48)" fill="{INK}"/>'
            for a in range(0, 180, 36)
        )
        + circle(48, 48, 9, RED),
        96,
        96,
    )


def coastline(sun):
    """Use identical geometry for the SVG and the top-first .op node stack."""
    layers = []
    paths = []

    def add(kind, key, x, y, w, h, color):
        layers.append(
            {
                "type": kind,
                "id": key,
                "name": key,
                "x": x,
                "y": y,
                "width": w,
                "height": h,
                "fill": [{"type": "solid", "color": color}],
            }
        )
        if kind == "ellipse":
            paths.append(circle(x + w // 2, y + h // 2, w // 2, color))
        else:
            paths.append(rect(x, y, w, h, color))

    add("rectangle", "Sky", 0, 0, 1440, 900, PAPER)
    add("ellipse", "Sun", 788, 88, 400, 400, sun)
    add("rectangle", "Sea", 0, 480, 1440, 420, BLUE)
    for i in range(21):
        dx = round(28 * sin(i * 1.9))
        w = 336 - 12 * i
        add("rectangle", f"Light-{i}", 988 - w // 2 + dx, 488 + i * 17, w, 8, PAPER)
    for i in range(54):
        y = round(252 + i * 7 + 58 * sin(i / 9))
        add("rectangle", f"Cliff-{i}", i * 12, y, 12, 900 - y, INK)
    for i in range(14):
        add("rectangle", f"Foam-{i}", i * 45, 775 + i * 8, 290, 4, SKY)
    board = {
        "type": "frame",
        "id": "coast",
        "name": "Coast",
        "layout": "none",
        "x": 0,
        "y": 0,
        "width": 1440,
        "height": 900,
        "children": layers[::-1],
    }
    return svg("".join(paths), 1440, 900), {"version": "1.1", "children": [board]}


def generate(assets):
    before, _ = coastline(BLUE)
    after, doc = coastline(RED)
    files = {
        "petals.svg": seal(),
        "folds.svg": ribbon(),
        "orbit.svg": orbit(),
        "fans.svg": fan(),
        "coast-blue.svg": before,
        "coast-red.svg": after,
        "coast.op": json.dumps(doc, indent=2) + "\n",
    }
    for name, data in files.items():
        (assets / name).write_text(data, encoding="utf-8", newline="\n")
    return set(files)
