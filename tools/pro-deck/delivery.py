"""Common configuration, local board checks and staged delivery."""

import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

from validate_deck import require


def options(parser):
    for key in ("font", "cjk-font", "display-font", "serif-font"):
        parser.add_argument("--" + key, type=Path, help="Local font file for " + key)
    parser.add_argument(
        "--renderer",
        choices=("none", "auto", "powerpoint", "soffice"),
        default=os.getenv("PRO_DECK_RENDERER", "none"),
    )
    parser.add_argument(
        "--renderer-path",
        type=Path,
        help="PowerPoint application or soffice executable",
    )
    args = parser.parse_args()
    # Builders import the layout only after parsing, so these overrides also
    # apply to the native theme and workbook defaults.
    for key in ("font", "cjk_font", "display_font", "serif_font", "renderer_path"):
        path = getattr(args, key)
        if path:
            os.environ["PRO_DECK_" + key.upper()] = str(path.expanduser().resolve())
    return args


def save_json(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


@contextmanager
def delivery(out):
    out = out.expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    require(not out.exists() or not any(out.iterdir()), "Use an empty output directory")
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "report"
        stage.mkdir()
        yield stage
        stage.replace(out)


def check_boards(path, layout):
    doc = json.loads(path.read_bytes())
    require(doc["version"] == "1.1" and len(doc["pages"]) == 1, "Bad document")
    boards = doc["pages"][0]["children"]
    seen = set()
    for board, page in zip(boards, layout, strict=True):
        require(
            board["name"] == f"{page.number:02}  {page.title}", "Board title mismatch"
        )
        require(
            board["type"] == "frame" and board["children"], "Expected populated frame"
        )
        for node in [board, *board["children"]]:
            require(node["id"] not in seen, "Repeated layer identifier")
            seen.add(node["id"])
            if node is board:
                continue
            for axis, size in (("x", "width"), ("y", "height")):
                require(
                    node[axis] >= 0
                    and node[size] >= 0
                    and node[axis] + node[size] <= board[size] + 0.01,
                    f"Layer outside board {page.number}: {node['name']}",
                )
        require(
            any(
                n["type"] == "text" and n["name"] == "Title" for n in board["children"]
            ),
            "Missing editable title",
        )
    return len(boards)
