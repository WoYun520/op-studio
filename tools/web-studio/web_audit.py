"""Exercise the deployed files in Chrome. Any finding makes export ineligible."""

import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import Error as PlaywrightError

from bundle import HERE, digest, inventory, require
from chrome import DESKTOP, MOBILE, SIZES, launch, settle, viewport

INSPECT = (HERE / "inspect.js").read_text()
FILLER = re.compile(r"\b(?:lorem|acme|todo|example\.com)\b", re.IGNORECASE)


def glyphs(session, selector):
    root = session.send("DOM.getDocument", {"depth": 0})["root"]["nodeId"]
    ids = session.send("DOM.querySelectorAll", {"nodeId": root, "selector": selector})[
        "nodeIds"
    ]
    counts = {}
    for node in ids:
        rows = session.send("CSS.getPlatformFontsForNode", {"nodeId": node})["fonts"]
        for row in rows:
            face = row["familyName"]
            require(
                row["isCustomFont"] and face in {"DM Sans 9pt", "JetBrains Mono"},
                f"Font substitution: {face}",
            )
            counts[face] = counts.get(face, 0) + row["glyphCount"]
    return counts


def money(cents):
    return f"${cents // 100}" if cents % 100 == 0 else f"${cents / 100:.2f}"


def inspect(page, row, out):
    def check(condition, issue):
        if not condition:
            row["errors"].append(issue)

    def state(name, font_selector=None):
        result = page.evaluate(INSPECT)
        row["errors"].extend(f"{name}: {s}" for s in result.pop("issues"))
        if font_selector:
            result["fontSamples"] = glyphs(session, font_selector)
        row["states"][name] = result

    page.wait_for_function("window.firstView")
    first = page.evaluate("window.firstView")
    row["firstView"] = first
    if tuple(row["size"]) in (DESKTOP, MOBILE):
        check(
            first["scrollY"] == 0
            and all(f["visible"] for f in first["fields"].values()),
            "First view missing proof or conversion content at DOM + 50 ms",
        )
    settle(page)
    session = page.context.new_cdp_session(page)
    session.send("DOM.enable")
    session.send("CSS.enable")
    check(
        page.evaluate("Array.from(document.fonts).every(f=>f.status==='loaded')"),
        "Unloaded font",
    )
    row["images"] = page.evaluate(
        "Array.from(document.images,i=>[i.getAttribute('src'),i.naturalWidth,i.naturalHeight])"
    )
    check(all(w > 0 and h > 0 for _, w, h in row["images"]), "Failed image")
    check(not FILLER.search(page.content()), "Placeholder found")
    check(
        page.evaluate("""Array.from(document.links).every(a => a.hasAttribute('download') ||
        (a.hash && document.getElementById(a.hash.slice(1))))"""),
        "Dead link",
    )
    state("initial", "body *:not(script,style)")
    check(
        len(row["states"]["initial"]["fontSamples"]) == 2,
        "Both branded families must paint glyphs",
    )
    loc = page.locator

    def click(css):
        node = loc(css)
        if row["size"][0] == MOBILE[0]:
            node.tap()
        else:
            node.click()

    def activate(button, selected):
        element = loc(button).nth(selected)
        if row["size"][0] == MOBILE[0]:
            element.tap()
        else:
            element.click()
        check(
            element.get_attribute("aria-pressed") == "true"
            and loc(button + "[aria-pressed=true]").count() == 1,
            button + " selection",
        )

    rendered = set()
    metrics = set()
    for i in (1, 2, 0):
        activate("[data-mode]", i)
        frame = loc(".screens figure[aria-hidden=false]")
        check(
            frame.get_attribute("id") == f"capture-{i + 1}" and frame.is_visible(),
            "Stale workflow",
        )
        rendered.add(frame.locator("img").get_attribute("src"))
        metrics.add(frame.locator(".inspect").inner_text())
        state(f"workflow-{i + 1}", ".screens figure[aria-hidden=false] figcaption *")
    check(len(rendered) == len(metrics) == 3, "Distinct proof and inspector needed")
    loc("[data-mode]").first.press("ArrowRight")
    check(
        loc("[data-mode]").nth(1).get_attribute("aria-pressed") == "true",
        "Keyboard selection",
    )
    activate("[data-mode]", 0)
    outputs = set()
    with TemporaryDirectory() as folder:
        for i in (1, 0):
            activate("[data-output]", i)
            figure = loc(".exhibit figure:visible")
            check(figure.get_attribute("id") == f"output-{i + 1}", "Stale comparison")
            outputs.add(figure.locator("img").get_attribute("src"))
            with page.expect_download() as download:
                click(".exhibit figure:visible a")
            received = Path(folder) / "received"
            download.value.save_as(received)
            expected = out / "deploy-bundle/assets" / download.value.suggested_filename
            check(digest(received) == digest(expected), "Invalid sample download")
            state(f"output-{i + 1}", ".exhibit figure:not([hidden]) *")
        check(len(outputs) == 2, "Duplicate output")
        labels = loc("#pricing").evaluate("n=>({...n.dataset})")
        discount = int(labels["discount"])
        for i in (1, 0):
            activate("[data-cycle]", i)
            for item in loc("[data-price]").all():
                cents = int(item.get_attribute("data-price")) * (100 - i * discount)
                check(
                    item.inner_text() == labels["currency"] + money(cents)[1:],
                    "Incorrect displayed rate",
                )
                period = item.locator("+ span").inner_text()
                check(
                    period
                    == (
                        labels["annual"].replace(
                            "{total}", labels["currency"] + money(cents * 12)[1:]
                        )
                        if i
                        else labels["monthly"]
                    ),
                    "Incorrect annual total",
                )
            state("annual" if i else "monthly", ".price *")
        for i, item in enumerate(loc("summary").all(), 1):
            item.click()
            check(
                item.locator("+ p").is_visible() and loc("details[open]").count() == 1,
                "FAQ disclosure failed",
            )
            state(f"faq-{i}", "details[open] p")
            item.click()
            check(not item.locator("+ p").is_visible(), "FAQ failed to collapse")
        for cta in (
            ".mast button",
            ".prime",
            "article:first-of-type .row",
            "article:last-of-type .row",
            ".light",
        ):
            click(cta)
            check(
                loc("dialog").is_visible()
                and loc("#plan").evaluate("s=>s.selectedIndex")
                == int(loc(cta).get_attribute("data-request")),
                "Plan not passed to drawer",
            )
            if cta != ".light":
                page.keyboard.press("Escape")
                check(
                    loc(cta).evaluate("el=>document.activeElement===el"),
                    "Lost modal return focus",
                )
        state("request", "dialog *")
        click("button[type=submit]")
        check(
            loc("[aria-invalid=true]").count() == 2 and loc("#issue").inner_text(),
            "Empty fields accepted",
        )
        state("errors", "dialog *")
        loc("#org").fill("Studio QA")
        loc("#email").fill("broken")
        click("button[type=submit]")
        check(
            loc("#email").get_attribute("aria-invalid") == "true"
            and loc("#org").input_value() == "Studio QA",
            "Invalid address or lost company",
        )
        loc("#email").fill("studio@example.test")
        click("button[type=submit]")
        check(
            loc("#ready").is_visible() and not loc("form").is_visible(),
            "Missing draft confirmation",
        )
        state("draft", "#ready *")
        with page.expect_download() as download:
            click("#save")
        dest = Path(folder) / "draft.txt"
        download.value.save_as(dest)
        draft = dest.read_text()
        check(
            all(
                value in draft
                for value in [
                    "Studio QA",
                    "studio@example.test",
                    loc("#plan").input_value(),
                ]
            ),
            "Incomplete draft",
        )
        click("#edit")
        check(loc("#org").input_value() == "Studio QA", "Draft edit lost fields")
        click("#dismiss")
        check(not loc("dialog").is_visible(), "Could not close dialog")
    session.detach()


def run(out, qa=False):
    files = inventory(out / "deploy-bundle")
    report = {"passed": False, "files": files, "viewports": []}
    path = out / "web-audit.json"
    if not qa:
        path.write_text(json.dumps(report))
    require(
        files == json.loads((out / "build.json").read_bytes())["files"],
        "Rebuild before audit",
    )
    with launch(out) as (browser, url):
        if qa:
            from qa import sheets

            return sheets(out, browser, url, files)
        report["chrome"] = browser.version
        for size in SIZES:
            row = {"size": list(size), "errors": [], "states": {}}
            report["viewports"].append(row)
            try:
                page = viewport(browser, url, size, row["errors"])
                try:
                    inspect(page, row, out)
                finally:
                    page.close()
            except (PlaywrightError, ValueError, OSError) as exc:
                row["errors"].append(str(exc)[:800])
            print(
                size,
                len(row["states"]),
                "states",
                row["errors"][:3] or "PASS",
                flush=True,
            )
    report["passed"] = all(
        not v["errors"] for v in report["viewports"]
    ) and files == inventory(out / "deploy-bundle")
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    require(report["passed"], f"Audit failed. Inspect {path}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    run(parser.parse_args().out.resolve())
