"""Extract foreground instances on macOS 14+ and save editable four-layer boards."""

import argparse
import json
import platform
import shutil
import subprocess
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

from PIL import Image, ImageOps

from composition import FILES, PREVIEW, compose
from preview import native_preview, tools

HERE = Path(__file__).resolve().parent


def has_vision():
    return (
        sys.platform == "darwin" and int(platform.mac_ver()[0].split(".")[0] or 0) >= 14
    )


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def extract(image, worker):
    with tempfile.TemporaryDirectory() as tmp:
        aligned, raw = Path(tmp) / "aligned.png", Path(tmp) / "coverage.bin"
        image.save(aligned, compress_level=1)
        run = subprocess.run(
            [worker, aligned, raw], check=True, stdout=subprocess.PIPE, timeout=120
        )
        count = int(run.stdout)
        coverage = raw.read_bytes()
        if count < 1 or len(coverage) != image.width * image.height:
            raise ValueError("Vision did not return a registered foreground mask")
        return count, Image.frombytes("L", image.size, coverage)


def split(source, title, max_edge, stage, worker, font, binaries):
    with Image.open(source) as original:
        image = ImageOps.exif_transpose(original).convert("RGB")
    original_size = image.size
    if max_edge:
        image.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
    image.info.clear()
    count, mask = extract(image, worker)
    info = compose(image, mask, title, stage, font)
    names = [*FILES, PREVIEW, "layers.op"]
    if binaries:
        names.append("op-preview.png")
        native_preview(stage / "layers.op", stage / names[-1], binaries, image.size)
    info.update(
        schema="op-studio.vision-layers/v1",
        method="VNGenerateForegroundInstanceMaskRequest",
        macOS=platform.mac_ver()[0],
        instances=count,
        sourceSha256=sha(source),
        sourceSize=original_size,
        width=image.width,
        height=image.height,
        coordinates="xywh-px-top-left",
        mode="RGBA8-straight",
        renderer="op export" if binaries else "Pillow",
        files={n: sha(stage / n) for n in names},
    )
    (stage / "layers.json").write_text(
        json.dumps(info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("photos", nargs="+", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--max-edge", type=int, help="Downsample before extraction")
    parser.add_argument(
        "--title", action="append", help="Supply one for all or repeat once per file"
    )
    parser.add_argument("--font", type=Path, help="Local font file (VISION_FONT)")
    parser.add_argument("--renderer", choices=("auto", "pillow", "op"), default="auto")
    parser.add_argument("--op", type=Path, help="OP Studio CLI (OP_BIN)")
    parser.add_argument(
        "--op-server", type=Path, help="Headless server (OP_HOST_WEB_SERVER)"
    )
    args = parser.parse_args()
    if not has_vision():
        parser.error(
            "Native foreground extraction requires macOS 14+ with Apple Vision"
        )
    if not shutil.which("xcrun"):
        parser.error("Install the Xcode command line tools for Swift and Apple Vision")
    titles = args.title or ["Form"]
    if len(titles) == 1:
        titles *= len(args.photos)
    if len(titles) != len(args.photos) or any(
        not t.strip() or not t.isprintable() for t in titles
    ):
        parser.error("Supply one nonempty single-line title or one per image")
    if args.max_edge is not None and args.max_edge < 512:
        parser.error("--max-edge must be at least 512")
    targets = [args.out / p.stem for p in args.photos]
    if len({p.name.casefold() for p in targets}) != len(targets) or any(
        p.exists() or p.is_symlink() or p.name in ("", ".", "..") for p in targets
    ):
        parser.error("Use distinct input stems and a fresh output directory")
    binaries = tools(args.renderer, args.op, args.op_server)
    if not binaries and args.renderer == "auto":
        print(
            "SKIP optional op export (missing CLI or host). Using Pillow for the composite.",
            file=sys.stderr,
        )
    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out) as tmp:
        worker = Path(tmp) / "foreground"
        subprocess.run(
            [
                "xcrun",
                "swiftc",
                "-O",
                "-warnings-as-errors",
                HERE / "Foreground.swift",
                "-o",
                worker,
            ],
            check=True,
        )
        for i, (photo, title) in enumerate(zip(args.photos, titles, strict=True)):
            stage = Path(tmp) / str(i)
            stage.mkdir()
            split(photo, title, args.max_edge, stage, worker, args.font, binaries)
        for i, target in enumerate(targets):
            (Path(tmp) / str(i)).rename(target)
            print(target)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
