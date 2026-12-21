"""Stream absolute canvas frames from an isolated Chromium page to libx264."""

import base64
import hashlib
import os
import shutil
import subprocess
from contextlib import contextmanager


def executable():
    for name in [
        os.getenv("CHROME_PATH"),
        "chromium",
        "google-chrome",
        "chrome",
        "chromium-browser",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
    ]:
        if name and (result := shutil.which(name)):
            return result
    raise RuntimeError("Install Chromium or Chrome and set CHROME_PATH")


@contextmanager
def open_stage(html):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=executable(),
            args=[
                "--force-color-profile=srgb",
                "--disable-accelerated-2d-canvas",
                "--no-proxy-server",
            ],
        )
        try:
            page = browser.new_page(offline=True)
            page.goto(html.resolve().as_uri() + "?export")
            page.evaluate("window.ready")
            if not page.evaluate(
                "typeof window.setFrame === 'function' && document.querySelectorAll('canvas').length === 1 && edit.watermark === 'none'"
            ):
                raise ValueError("Invalid stage")

            def capture(number):
                data = page.evaluate(
                    """async n => {
                    if (await window.setFrame(n) !== n) throw Error('Seek failed');
                    return document.querySelector('canvas').toDataURL('image/png').split(',')[1];
                }""",
                    number,
                )
                return base64.b64decode(data, validate=True)

            yield capture
        finally:
            browser.close()


def export(out, plan):
    indices = sorted(
        {s["start"] + s["frames"] // 2 for s in plan["scenes"]}
        | {0, plan["frames"] - 1},
        reverse=True,
    )
    target = out / "pending.mp4"
    command = [
        "ffmpeg",
        "-n",
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-f",
        "image2pipe",
        "-framerate",
        "60",
        "-c:v",
        "png",
        "-i",
        "pipe:0",
        "-an",
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "15",
        "-x264-params",
        "colorprim=bt709:transfer=bt709:colormatrix=bt709",
        "-movflags",
        "+faststart",
        target,
    ]
    with open_stage(out / "film.html") as capture:
        expected = {k: hashlib.sha256(capture(k)).hexdigest() for k in indices}
        with subprocess.Popen(command, stdin=subprocess.PIPE) as proc:
            try:
                for k in range(plan["frames"]):
                    data = capture(k)
                    if (
                        k in expected
                        and expected[k] != hashlib.sha256(data).hexdigest()
                    ):
                        raise ValueError(f"Non-repeatable frame {k}")
                    proc.stdin.write(data)
                    if k % 300 == 0:
                        print(plan["aspect"], k, "/", plan["frames"], flush=True)
                proc.stdin.close()
                if proc.wait():
                    raise RuntimeError("Encoder failed")
            finally:
                if proc.poll() is None:
                    proc.kill()
    return target, expected
