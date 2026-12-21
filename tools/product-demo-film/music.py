"""Optional offline soundtrack. No samples, third-party sessions or stored tracks."""

import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from project import FORMATS
from verify import inspect, verify

RATE = 48000
PER_FRAME = RATE // 60


def validate(samples, frames):
    if samples.shape != (frames * PER_FRAME, 2) or not np.isfinite(samples).all():
        raise ValueError("Expected finite stereo samples at exactly 800 per frame")
    peak = float(np.abs(samples).max())
    if peak > 1 or peak < 0.0001:
        raise ValueError("Clipping or silence")
    power = np.sqrt(np.mean(samples**2, axis=0))
    if any(v < 0.0001 for v in power):
        raise ValueError("Silent channel")
    return {"peak": peak, "rms": power.tolist(), "samples": len(samples)}


def synth(frames):
    """A short phrase in two registers, with a soft attack and a clean tail."""
    mix = np.zeros((frames * PER_FRAME, 2), dtype="<f4")
    phrase = (0, 7, 12, 14, 9, 7, 4, 2)
    for beat, start in enumerate(range(0, len(mix) - 2 * RATE, 36000)):
        semitones = phrase[beat % len(phrase)]
        frequency = 220 * 2 ** (semitones / 12)
        n = min(len(mix) - start, 2 * RATE)
        t = np.arange(n) / RATE
        env = (
            (1 - np.exp(-25 * t))
            * np.exp(-2.6 * t)
            * np.minimum(1, (n - np.arange(n)) / 4000)
        )
        phase = 2 * np.pi * frequency * t
        voice = (
            0.24
            * env
            * (np.sin(phase) + 0.22 * np.sin(phase * 2) + 0.15 * np.sin(phase / 2))
        )
        pan = 0.12 * np.sin(beat)
        mix[start : start + n] += voice[:, None] * np.array([0.85 - pan, 0.85 + pan])
    return mix


def decode(track, frames):
    # Read one extra frame to detect a track longer than the locked cut.
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-i",
            track,
            "-map",
            "0:a:0",
            "-t",
            str((frames + 1) / 60),
            "-ar",
            str(RATE),
            "-ac",
            "2",
            "-f",
            "f32le",
            "pipe:1",
        ]
    )
    return np.frombuffer(raw, dtype="<f4").reshape(-1, 2)


def local_mix(movie, stems, work):
    home = os.getenv("REELCUE_HOME")
    if not home:
        raise ValueError("Set REELCUE_HOME only when requesting a local mix")
    cue = Path(home) / "scripts/cue.py"
    python = Path(os.getenv("REELCUE_PYTHON", Path(home) / ".venv/bin/python"))
    if not cue.is_file() or not python.is_file():
        raise ValueError("Check the local mixer installation")
    preview = work / "preview"
    subprocess.run([python, cue, "finish", movie, stems, preview], check=True)
    return preview / "full.wav"


def rescore(movie, aspect, out, *, track=None, stems=None, synthetic=False):
    if sum([track is not None, stems is not None, synthetic]) != 1:
        raise ValueError("Select a single soundtrack source")
    if out.exists() or out.suffix.lower() != ".mp4":
        raise ValueError("Select a new MP4 destination")
    inspect(movie, aspect, False)
    frames = FORMATS[aspect][2]
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as scratch:
        work = Path(scratch)
        if stems is not None:
            track = local_mix(movie, stems, work)
        signal = synth(frames) if synthetic else decode(track, frames)
        metrics = validate(signal, frames)
        candidate = work / "mix.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-n",
                "-v",
                "error",
                "-i",
                movie,
                "-f",
                "f32le",
                "-ar",
                str(RATE),
                "-ac",
                "2",
                "-i",
                "pipe:0",
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-movflags",
                "+faststart",
                candidate,
            ],
            input=signal.tobytes(),
            check=True,
        )
        report = verify(candidate, aspect, movie)
        candidate.rename(out)
        return report | {"music": metrics}
