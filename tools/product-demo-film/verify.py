"""Validate presentation times, stream properties and a bit-exact picture lock."""

import hashlib
import json
import subprocess
from fractions import Fraction

from check_watermark import check_frame
from project import FORMATS


def probe(movie):
    raw = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-of", "json", movie]
    )
    return json.loads(raw)["streams"]


def lock(movie):
    # Include H.264 decoder configuration, packet order and timing in the lock.
    packets = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_packets",
                "-show_streams",
                "-show_data_hash",
                "sha256",
                "-show_entries",
                "packet=pts,dts,duration,flags,size,data_hash:stream=codec_name,extradata_hash,time_base",
                "-of",
                "json",
                movie,
            ]
        )
    )
    (stream,) = packets["streams"]
    if (
        not stream.get("extradata_hash")
        or not packets["packets"]
        or not all(
            p.get("data_hash")
            and {"pts", "dts", "duration", "flags", "size"} <= p.keys()
            for p in packets["packets"]
        )
    ):
        raise ValueError("Missing packet proof")
    canonical = json.dumps(packets, sort_keys=True, separators=(",", ":")).encode()
    payload = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            movie,
            "-map",
            "0:v:0",
            "-c:v",
            "copy",
            "-f",
            "hash",
            "-hash",
            "sha256",
            "-",
        ],
        text=True,
    )
    return {
        "packets": len(packets["packets"]),
        "packetTableSha256": hashlib.sha256(canonical).hexdigest(),
        "streamSha256": payload.strip().split("=")[1],
    }


def inspect(movie, aspect, audio):
    width, height, count = FORMATS[aspect]
    streams = probe(movie)
    (video,) = [s for s in streams if s["codec_type"] == "video"]
    tracks = [s for s in streams if s["codec_type"] == "audio"]
    expected = {
        "width": width,
        "height": height,
        "codec_name": "h264",
        "pix_fmt": "yuv420p",
        "nb_frames": str(count),
        "color_space": "bt709",
        "color_primaries": "bt709",
        "color_transfer": "bt709",
    }
    if any(video.get(k) != value for k, value in expected.items()) or len(
        streams
    ) != 1 + int(audio):
        raise ValueError("Unexpected stream properties")
    if (
        any(Fraction(video[k]) != 60 for k in ("r_frame_rate", "avg_frame_rate"))
        or abs(float(video["duration"]) - count / 60) > 0.0001
    ):
        raise ValueError("Frame clock mismatch")
    if len(tracks) != int(audio) or (
        audio
        and (
            tracks[0]["codec_name"] != "aac"
            or tracks[0]["sample_rate"] != "48000"
            or tracks[0]["channels"] != 2
            or abs(float(tracks[0]["duration"]) - count / 60) > 0.024
        )
    ):
        raise ValueError("Expected matching audio format and duration")
    return expected | {
        "fps": 60,
        "seconds": count / 60,
        "audio": "aac" if audio else "silent",
    }


def scan(movie, aspect):
    width, height, count = FORMATS[aspect]
    size = width * height * 3
    with subprocess.Popen(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-i",
            movie,
            "-an",
            "-fps_mode",
            "passthrough",
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "pipe:1",
        ],
        stdout=subprocess.PIPE,
    ) as decoder:
        try:
            for k in range(count):
                raw = decoder.stdout.read(size)
                if len(raw) != size:
                    raise ValueError(f"Truncated at frame {k}")
                try:
                    check_frame(raw, width, height)
                except ValueError as error:
                    raise ValueError(f"Frame {k} failed. {error}") from error
            if decoder.stdout.read(1) or decoder.wait():
                raise ValueError("Decoder failure or unexpected extra frames")
        finally:
            if decoder.poll() is None:
                decoder.kill()
    return {"decodedFrames": count, "fluorescentPixels": 0, "marginViolations": 0}


def verify(movie, aspect, reference=None):
    result = inspect(movie, aspect, reference is not None)
    digest = lock(movie)
    if digest["packets"] != FORMATS[aspect][2]:
        raise ValueError("Unexpected packet count")
    if reference is not None and digest != lock(reference):
        raise ValueError("Encoded picture or packet timing changed")
    return (
        result | digest | scan(movie, aspect) | {"pictureLocked": reference is not None}
    )
