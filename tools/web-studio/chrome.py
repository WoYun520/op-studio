"""Keep proof runs on loopback with the installed Chrome binary."""

import contextlib
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

DESKTOP = (1440, 900)
MOBILE = (390, 844)
SIZES = [(1920, 1080), DESKTOP, (1024, 768), (768, 1024), MOBILE]


class Silent(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@contextlib.contextmanager
def launch(out):
    handler = partial(Silent, directory=str(out / "deploy-bundle"))
    with (
        ThreadingHTTPServer(("127.0.0.1", 0), handler) as server,
        sync_playwright() as pw,
    ):
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            executable = os.environ.get("CHROME_PATH") or os.environ.get("CHROME_BIN")
            browser = pw.chromium.launch(
                executable_path=executable,
                channel=None if executable else "chrome",
                headless=True,
                args=[
                    "--no-proxy-server",
                    "--disable-background-networking",
                    "--disable-component-update",
                ],
            )
            try:
                yield browser, f"http://127.0.0.1:{server.server_port}/"
            finally:
                browser.close()
        finally:
            server.shutdown()
            thread.join()


def viewport(browser, url, size, errors, scale=1, motion="reduce"):
    w, h = size
    page = browser.new_page(
        viewport={"width": w, "height": h},
        device_scale_factor=scale,
        reduced_motion=motion,
        locale="en-US",
        has_touch=size == MOBILE,
        service_workers="block",
    )
    page.set_default_timeout(5000)

    def intercept(route):
        if route.request.url.startswith(url):
            route.continue_()
        else:
            errors.append("External request: " + route.request.url)
            route.abort()

    page.route("**/*", intercept)
    page.on(
        "console",
        lambda msg: (
            errors.append("Console: " + msg.text) if msg.type == "error" else None
        ),
    )
    page.on("pageerror", lambda exc: errors.append("Page: " + str(exc)))
    page.on(
        "response",
        lambda r: errors.append(f"{r.status} {r.url}") if r.status >= 400 else None,
    )
    page.on("requestfailed", lambda r: errors.append(f"{r.failure} {r.url}"))
    page.add_init_script(path=Path(__file__).with_name("first-view.js"))
    page.goto(url, wait_until="domcontentloaded")
    return page


def settle(page):
    page.evaluate("""async () => {
        await document.fonts.ready;
        await Promise.all(Array.from(document.images, img => {
          img.loading = "eager";
          return img.decode().catch(()=>{});
        }));
        await new Promise(resolve => requestAnimationFrame(()=>requestAnimationFrame(resolve)));
    }""")
