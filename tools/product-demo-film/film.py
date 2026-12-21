"""Render, inspect and optionally score both offline product cuts."""

import argparse
import json
from pathlib import Path

from capture import export
from music import rescore
from project import FORMATS, SAMPLE, build
from verify import verify


def produce(path, out, aspect=None, render=False):
    choices = [aspect] if aspect else list(FORMATS)
    folders = [out / name for name in choices]
    if any(folder.exists() and any(folder.iterdir()) for folder in folders):
        raise ValueError("Choose empty output folders")
    for name, folder in zip(choices, folders, strict=True):
        plan = build(path, name, folder)
        if render:
            path_tmp, seeks = export(folder, plan)
            report = verify(path_tmp, name)
            report["reverseSeeks"] = seeks
            (folder / "report.json").write_text(json.dumps(report, indent=2) + "\n")
            path_tmp.rename(folder / "picture.mp4")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for mode in ("build", "render"):
        child = commands.add_parser(mode)
        child.add_argument("manifest", type=Path, nargs="?", default=SAMPLE)
        child.add_argument("--format", choices=FORMATS)
        child.add_argument("--out", required=True, type=Path)
        child.add_argument("--watermark", choices=["none"], default="none")
    for mode in ("verify", "rescore"):
        child = commands.add_parser(mode)
        child.add_argument("movie", type=Path)
        child.add_argument("--format", choices=FORMATS, required=True)
        if mode == "verify":
            child.add_argument(
                "--reference",
                type=Path,
                help="Silent original when checking an AAC mix",
            )
        else:
            child.add_argument("--out", type=Path, required=True)
            choice = child.add_mutually_exclusive_group(required=True)
            choice.add_argument("--track", type=Path)
            choice.add_argument("--synth", action="store_true")
            choice.add_argument("--reelcue-stems", type=Path)
    args = parser.parse_args()
    if args.action in ("build", "render"):
        produce(args.manifest, args.out, args.format, args.action == "render")
    else:
        if args.action == "verify":
            report = verify(args.movie, args.format, args.reference)
        else:
            report = rescore(
                args.movie,
                args.format,
                args.out,
                track=args.track,
                synthetic=args.synth,
                stems=args.reelcue_stems,
            )
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
