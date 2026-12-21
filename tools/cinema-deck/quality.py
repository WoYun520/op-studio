"""Validate generated streams and every decoded frame, including smoke runs."""

import json
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np


def reject_lime(raw, number):
    # Screen out low-green and high-blue pixels before using signed arithmetic.
    rgb = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
    if rgb[::97].max() < 128 or rgb[::97].min() > 245:
        raise ValueError(f"Blank source or missing paint at frame {number}")
    candidates = (rgb[:, 1] >= 224) & (rgb[:, 2] <= 89)
    r, g, b = rgb[candidates].astype(np.int16).T
    if np.any(
        (20 * b <= 7 * g) & (g - b <= 20 * (g - r)) & (20 * (g - r) <= 10 * (g - b))
    ):
        raise ValueError(f"Fluorescent yellow-green in frame {number}")


def verify(path: Path, frames: int, sound: bool):
    result = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_streams",
            "-of",
            "json",
            path,
        ]
    )
    streams = json.loads(result)["streams"]
    (video,) = [s for s in streams if s["codec_type"] == "video"]
    audio = [s for s in streams if s["codec_type"] == "audio"]
    required = {
        "codec_name": "h264",
        "width": 1920,
        "height": 1080,
        "pix_fmt": "yuv420p",
        "color_space": "bt709",
        "color_transfer": "bt709",
        "color_primaries": "bt709",
        "nb_frames": str(frames),
    }
    if (
        any(video.get(k) != v for k, v in required.items())
        or Fraction(video["avg_frame_rate"]) != 60
        or abs(float(video["duration"]) - frames / 60) > 0.001
    ):
        raise ValueError("Unexpected video format or duration")
    if len(audio) != int(sound) or (
        sound
        and (
            audio[0]["codec_name"] != "aac"
            or audio[0]["sample_rate"] != "48000"
            or audio[0]["channels"] != 2
            or abs(float(audio[0]["duration"]) - frames / 60) > 0.025
        )
    ):
        raise ValueError("Unexpected audio format or duration")
    with subprocess.Popen(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-i",
            path,
            "-an",
            "-fps_mode",
            "passthrough",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "pipe:1",
        ],
        stdout=subprocess.PIPE,
    ) as proc:
        try:
            size = 1920 * 1080 * 3
            for k in range(frames):
                raw = proc.stdout.read(size)
                if len(raw) != size:
                    raise ValueError("Truncated video")
                reject_lime(raw, k)
            if proc.stdout.read(1) or proc.wait():
                raise ValueError("Extra frames or decoder failure")
        finally:
            if proc.poll() is None:
                proc.kill()
    return dict(
        required,
        fps=60,
        audio="aac" if sound else "silent",
        decodedFrames=frames,
        fluorescentPixels=0,
    )
