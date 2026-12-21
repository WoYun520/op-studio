"""Pack an interactive deck and encode its deterministic 60 Hz timeline."""

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
import wave
from functools import partial
from pathlib import Path

from browser import Backend, chrome
from quality import verify

HERE = Path(__file__).resolve().parent


def seek_check(source, deck):
    """Seek backwards through the cuts, then compare in forward order."""
    samples = {0, deck["total"] - 1}
    samples.update(s["start"] + s["cut"] // 2 for s in deck["scenes"])
    hashes = {
        i: hashlib.sha256(source.frame(i)).hexdigest()
        for i in sorted(samples, reverse=True)
    }
    if len(hashes) > 1 and len(set(hashes.values())) < 2:
        raise ValueError("Frozen deck")
    for i in sorted(samples):
        if hashlib.sha256(source.frame(i * 2, 120)).hexdigest() != hashes[i]:
            raise ValueError(f"Seek mismatch at {i}")
    return hashes


def encode(source, deck, out, sound, samples):
    work = out / "pending.mp4"
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-n",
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
    ]
    if sound:
        cmd += ["-i", out / "score.wav", "-c:a", "aac", "-b:a", "192k"]
    else:
        cmd += ["-an"]
    cmd += [
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv",
        "-colorspace",
        "bt709",
        "-color_trc",
        "bt709",
        "-color_primaries",
        "bt709",
        "-c:v",
        "libx264",
        "-x264-params",
        "colorprim=bt709:transfer=bt709:colormatrix=bt709",
        "-preset",
        "veryfast",
        "-crf",
        "16",
        "-movflags",
        "+faststart",
        work,
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
        try:
            for k in range(deck["total"]):
                png = source.frame(k)
                if k in samples and hashlib.sha256(png).hexdigest() != samples[k]:
                    raise ValueError(f"Linear playback changed frame {k}")
                if (
                    png[:8] != b"\x89PNG\r\n\x1a\n"
                    or png[16:24] != b"\0\0\x07\x80\0\0\x04\x38"
                ):
                    raise ValueError(f"Expected a 1920x1080 PNG at {k}")
                encoder.stdin.write(png)
            encoder.stdin.close()
            if encoder.wait() != 0:
                raise RuntimeError("Video encoding failed")
        finally:
            if encoder.poll() is None:
                encoder.kill()
    return work


def analyze(video, enabled):
    if not enabled:
        return "disabled"
    home = os.getenv("REELCUE_HOME")
    if not home:
        return "unavailable"
    analyzer = Path(home) / "scripts/video_analyzer.py"
    python = Path(os.environ.get("REELCUE_PYTHON", Path(home) / ".venv/bin/python"))
    if not analyzer.is_file() or not python.is_file():
        return "unavailable"
    subprocess.run([python, analyzer, video, video.with_name("video.json")], check=True)
    return "analyzed"


def render(
    script: Path,
    out: Path,
    *,
    smoke=False,
    silent=False,
    reelcue=False,
    backend: Backend | None = None,
):
    out.mkdir(exist_ok=True, parents=True)
    if any(out.iterdir()):
        raise ValueError("Select an empty output directory")
    cmd = ["node", HERE / "build.mjs", script, out]
    if smoke:
        cmd.append("--smoke")
    if silent:
        cmd.append("--silent")
    subprocess.run(cmd, check=True)
    deck = json.loads((out / "timeline.json").read_bytes())
    if not silent:
        with wave.open(str(out / "score.wav"), "rb") as score:
            if (
                score.getnchannels(),
                score.getsampwidth(),
                score.getframerate(),
                score.getnframes(),
            ) != (2, 3, 48000, deck["total"] * 800):
                raise ValueError("Score clock mismatch")
    factory = backend or partial(chrome, live=smoke)
    with factory(out / "deck.html") as source:
        samples = seek_check(source, deck)
        work = encode(source, deck, out, not silent, samples)
    report = verify(work, deck["total"], not silent)
    video = work.rename(out / "deck.mp4")
    report.update(reverseSeeks=samples, reelcue=analyze(video, reelcue))
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "script", type=Path, nargs="?", default=HERE / "examples/monograph.json"
    )
    parser.add_argument("--out", type=Path)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--silent", action="store_true")
    parser.add_argument(
        "--reelcue",
        action="store_true",
        help="Run the optional local analyzer after export",
    )
    args = parser.parse_args()
    out = args.out or Path(tempfile.mkdtemp(prefix="deck-"))
    print(out, flush=True)
    print(
        json.dumps(
            render(
                args.script,
                out,
                smoke=args.smoke,
                silent=args.silent,
                reelcue=args.reelcue,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
