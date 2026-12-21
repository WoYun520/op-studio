"""Bind commercial review notes to the exact Chrome frames that were inspected."""

import json
from pathlib import Path

from bundle import digest, inventory, require


def originals(index):
    images = {f["file"]: f["sha256"] for f in index["frames"]}
    # Stable but unrelated to scroll order. Captions and expected outcomes are omitted.
    return sorted(images.items(), key=lambda pair: pair[1])


def worksheet(out, index):
    fields = ["proof", "action", "finding", "verdict"]
    rows = [
        {"file": f"evidence/{name}", "sha256": sha, **dict.fromkeys(fields, "")}
        for name, sha in originals(index)
    ]
    path = out / "review-input.json"
    if path.exists():
        previous = json.loads(path.read_text())
        if [(f["file"], f["sha256"]) for f in previous["frames"]] == [
            (f["file"], f["sha256"]) for f in rows
        ]:
            return
        # Preserve completed and partial notes when new frames replace old ones.
        path.rename(out / f"review-previous-{digest(path)[:12]}.json")
    if not path.exists():
        path.write_text(
            json.dumps(
                {"reviewer": "", "buyer": "", "swap": "", "frames": rows}, indent=2
            )
            + "\n"
        )


def publish(out, notes):
    audit = json.loads((out / "web-audit.json").read_text())
    index = json.loads((out / "qa-index.json").read_text())
    require(
        audit["passed"]
        and audit["files"] == index["files"] == inventory(out / "deploy-bundle"),
        "Browser audit and captures must match the deployment",
    )
    data = json.loads(notes.read_text())
    require(
        all(data[k].strip() for k in ("reviewer", "buyer", "swap")),
        "Record reviewer scope, buyer and brand swap",
    )
    expected = originals(index)
    rows = data["frames"]
    require(len(rows) == len(expected) > 0, "Review all frames")
    passed = True
    lines = [
        "# Commercial blind review",
        "",
        data["reviewer"],
        "",
        data["buyer"],
        "",
        "## Brand swap",
        "",
        data["swap"],
        "",
        "## Conversion path",
        "",
        "| Frame | Specific proof | Visitor action | Observation and retest | Result |",
        "| --- | --- | --- | --- | --- |",
    ]
    for (name, sha), row in zip(expected, rows, strict=True):
        path = Path("evidence") / name
        require(
            Path(name).name == name
            and row["file"] == path.as_posix()
            and row["sha256"] == sha == digest(out / path),
            f"Missing or stale review of {name}",
        )
        fields = [row[key].strip() for key in ("proof", "action", "finding", "verdict")]
        require(
            all(fields) and fields[-1] in ("pass", "revise"),
            f"Complete the review of {name}",
        )
        passed &= fields[-1] == "pass"
        values = " | ".join(
            field.replace("|", "\\|").replace("\n", " ") for field in fields
        )
        lines.append(f"| [{name}]({path.as_posix()}) | {values} |")
    outcome = "Pass" if passed else "Revise"
    lines += [
        "",
        f"**{outcome}** across {len(rows)} reviewed frames. The review measures comprehension and visual quality. It does not measure sales or conversion lift.",
        "",
    ]
    (out / "blind-judge.md").write_text("\n".join(lines))
    require(passed, "Review requests revisions. See blind-judge.md")
    return out / "blind-judge.md"
