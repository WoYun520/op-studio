"""Build, exercise, photograph or export the static studio site."""

import argparse
import os
import sys
from pathlib import Path

from bundle import HERE, build, export


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for cmd in ("build", "audit", "qa", "export", "release", "judge"):
        sub = commands.add_parser(cmd)
        sub.add_argument("--out", type=Path, default=Path("delivery"))
        if cmd in ("build", "release"):
            sub.add_argument("--brief", type=Path, default=HERE / "site-brief.json")
        if cmd in ("audit", "qa", "release"):
            sub.add_argument(
                "--chrome", type=Path, help="Chrome executable (or use CHROME_PATH)"
            )
        if cmd == "judge":
            sub.add_argument("--review", type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    if getattr(args, "chrome", None):
        os.environ["CHROME_PATH"] = str(args.chrome.resolve())
    if args.action == "build":
        print(build(args.brief.resolve(), out))
    elif args.action == "export":
        print(export(out))
    elif args.action == "judge":
        from blind_judge import publish

        print(publish(out, args.review or out / "review-input.json"))
    elif args.action == "release":
        from web_audit import run

        build(args.brief.resolve(), out)
        run(out)
        print(export(out))
    else:
        from web_audit import run

        run(out, qa=args.action == "qa")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as err:
        sys.exit(str(err))
