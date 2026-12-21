"""Capture actual viewport frames and pair live interaction states without restyling the site."""

import json
import math
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont, ImageOps

from blind_judge import worksheet
from bundle import ROOT, digest, require
from chrome import DESKTOP, MOBILE, settle, viewport


def sheet(items, columns, size, path):
    w, h = size
    gap = 24
    caption = 46
    width = columns * (w + gap) + gap
    rows = math.ceil(len(items) / columns)
    height = rows * (h + caption + gap) + gap
    result = Image.new("RGB", (width, height), "#e3e3e0")
    draw = ImageDraw.Draw(result)
    font = ImageFont.truetype(
        ROOT / "crates/op-host-desktop/assets/fonts/JetBrainsMono-VF.ttf", 17
    )
    for i, (label, image) in enumerate(items):
        x = gap + i % columns * (w + gap)
        y = gap + i // columns * (h + caption + gap)
        draw.text((x, y + 6), label, "#17191b", font=font)
        tile = ImageOps.contain(image, (w, h), Image.Resampling.LANCZOS)
        result.paste(
            tile, (x + (w - tile.width) // 2, y + caption + (h - tile.height) // 2)
        )
    result.save(path)


def photo(blob):
    return Image.open(BytesIO(blob)).convert("RGB")


def sections(page, size, out, frames):
    w, h = size
    name = "desktop" if size == DESKTOP else "mobile"
    items = []

    def take(label, y):
        page.evaluate("y=>scrollTo({top:y,behavior:'instant'})", round(y))
        settle(page)
        index = len(items) + 1
        path = out / "evidence" / f"{name}-{index:02}.png"
        unit = photo(page.screenshot(path=path))
        require(unit.size == (w, h), "Unexpected clip")
        items.append((f"0{index}   /   {label}", unit))
        frames.append(
            {
                "file": path.name,
                "view": name,
                "label": label,
                "width": w,
                "height": h,
                "y": page.evaluate("scrollY"),
                "sha256": digest(path),
            }
        )

    def bounds(selector):
        return page.locator(selector).evaluate("n=>[n.offsetTop,n.offsetHeight]")

    take("Workbench", 0)
    y, height = bounds("#compare")
    take("Output comparison", y + (height - h) / 2)
    y, height = bounds("#pricing")
    if height > h:
        first, block = bounds(".ledger")
        take("Rates and billing", y - 12)
        take("Plan comparison", first + (block - h) / 2)
    else:
        take("Plans and billing", y + (height - h) / 2)
    take("FAQ and walkthrough", page.evaluate("document.body.scrollHeight"))
    if size == MOBILE:
        page.locator(".light").tap()
        page.locator("button[type=submit]").tap()
        take("Form validation", page.evaluate("scrollY"))
    sheet(
        items,
        2 if size == DESKTOP else 3,
        (1008, 630) if size == DESKTOP else (390, 844),
        out / f"qa-{name}-sections.png",
    )


def interaction(page, out, frames):
    # Each tile is a pair of unaltered element screenshots. The first row compares
    # the workbench and downloads, the second compares billing and validation.
    items = []

    def take(selector):
        settle(page)
        node = page.locator(selector)
        if selector == "#pricing":
            node.evaluate("n => n.scrollIntoView({block:'center',behavior:'instant'})")
            box = node.bounding_box()
            box.update(x=0, width=DESKTOP[0])
            return photo(page.screenshot(clip=box))
        return photo(node.screenshot())

    def pair(title, a, b):
        gap = 12
        unit = Image.new(
            "RGB", (a.width + b.width + gap, max(a.height, b.height)), "#e3e3e0"
        )
        unit.paste(a, (0, 0))
        unit.paste(b, (a.width + gap, 0))
        items.append((title, unit))
        path = out / "evidence" / f"interaction-{len(items):02}.png"
        unit.save(path)
        frames.append(
            {"file": path.name, "view": "pair", "label": title, "sha256": digest(path)}
        )

    page.locator("[data-mode]").nth(1).click()
    deck = take(".bench")
    page.locator("[data-mode]").nth(2).click()
    pair("01   /   Workflow      Second   →   Third", deck, take(".bench"))
    flat = take("#compare")
    page.locator("[data-output]").nth(1).click()
    pair(
        "02   /   One edit      First   →   Second",
        flat,
        take("#compare"),
    )
    monthly = take("#pricing")
    page.locator("[data-cycle=year]").click()
    pair("03   /   Billing       Monthly   →   Annual", monthly, take("#pricing"))
    page.locator(".light").click()
    form = take("dialog")
    page.locator("button[type=submit]").click()
    pair("04   /   Walkthrough   Open   →   Required fields", form, take("dialog"))
    sheet(items, 2, (1400, 580), out / "qa-interactive-states.png")


def sheets(out, browser, url, files):
    errors = []
    frames = []
    (out / "evidence").mkdir(exist_ok=True)
    page = viewport(browser, url, DESKTOP, errors, scale=2)
    settle(page)
    hero = out / "qa-desktop-hero-1440.png"
    require(photo(page.screenshot(path=hero)).size == (2880, 1800), "Expected 2x hero")
    page.close()
    for size in [DESKTOP, MOBILE]:
        page = viewport(browser, url, size, errors)
        settle(page)
        sections(page, size, out, frames)
        page.close()
    page = viewport(browser, url, DESKTOP, errors)
    settle(page)
    interaction(page, out, frames)
    page.close()
    require(not errors, str(errors))
    report = {
        "chrome": browser.version,
        "files": files,
        "frames": frames,
        "hero": digest(hero),
    }
    (out / "qa-index.json").write_text(json.dumps(report, indent=2) + "\n")
    worksheet(out, report)
    print(f"Captured {len(frames)} labeled frames and a 2x hero in {out}")
