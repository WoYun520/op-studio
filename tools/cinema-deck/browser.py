"""MIT browser frame source. No server or downloaded browser build required."""

import base64
import os
import shutil
from collections.abc import Callable
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from typing import Protocol


class FrameSource(Protocol):
    def frame(self, number: int, fps: int = 60) -> bytes:
        """Return one complete 1920 by 1080 PNG at absolute time number / fps."""
        ...


Backend = Callable[[Path], AbstractContextManager[FrameSource]]


def chrome_path():
    for option in [
        os.getenv("CHROME_PATH"),
        "chromium",
        "chromium-browser",
        "google-chrome",
        "chrome",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
    ]:
        if option and (found := shutil.which(option)):
            return found
    raise RuntimeError("Install Chrome or Chromium and set CHROME_PATH")


class CanvasCDP:
    def __init__(self, session):
        self.session = session

    def frame(self, number, fps=60):
        if type(number) is not int or number < 0 or type(fps) is not int or fps <= 0:
            raise ValueError("Expected a nonnegative frame and positive integer fps")
        command = f"""(async () => {{
          const actual = await window.setFrame({number}, {fps});
          if (actual !== {number} * 60 / {fps}) throw Error('Frame outside edit');
          return document.querySelector('canvas').toDataURL('image/png');
        }})()"""
        answer = self.session.send(
            "Runtime.evaluate",
            {
                "expression": command,
                "awaitPromise": True,
                "returnByValue": True,
                "timeout": 30000,
            },
        )
        if "exceptionDetails" in answer:
            raise RuntimeError(answer["exceptionDetails"]["text"])
        uri = answer["result"]["value"]
        if not uri.startswith("data:image/png;base64,"):
            raise ValueError("Canvas export failed")
        return base64.b64decode(uri.split(",", 1)[1], validate=True)


def test_live(page):
    """Exercise the same keys and Web Audio context as an audience session."""
    for key, condition in [
        ("ArrowRight", "s.index===1"),
        ("ArrowLeft", "s.index===0"),
        ("m", "s.muted"),
        ("a", "s.auto"),
        ("a", "!s.auto"),
    ]:
        page.keyboard.press(key)
        page.wait_for_function(
            "() => {const s=window.statusDeck();return " + condition + "}"
        )
    page.wait_for_function("window.statusDeck().audio==='running'")


@contextmanager
def chrome(html, *, live=False):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as driver:
        browser = driver.chromium.launch(
            executable_path=chrome_path(),
            headless=True,
            args=[
                "--enable-unsafe-swiftshader",
                "--disable-accelerated-2d-canvas",
                "--force-color-profile=srgb",
                "--no-proxy-server",
            ],
        )
        try:
            page = browser.new_page(
                viewport={"width": 1920, "height": 1080}, offline=True
            )
            page.set_default_timeout(30000)
            url = html.resolve().as_uri()
            if live:
                page.goto(url)
                page.evaluate("window.ready")
                test_live(page)
            page.goto(url + "?headless=1")
            page.evaluate("window.ready")
            if not page.evaluate("document.querySelector('aside').hidden"):
                raise ValueError("Playback controls must be hidden")
            yield CanvasCDP(page.context.new_cdp_session(page))
        finally:
            browser.close()
