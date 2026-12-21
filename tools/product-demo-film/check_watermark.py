"""Check reserved paper margins on every frame of the generated stage."""

import numpy as np


def check_margins(frame):
    # Keep the stage edges blank, including the top-right signature area.
    # Compression can move the paper value by a few RGB levels.
    h, w, _ = frame.shape
    x, y = w // 40, h // 20
    for region in (frame[:y], frame[-y:], frame[y:-y, :x], frame[y:-y, -x:]):
        for channel, target in enumerate((248, 246, 240)):
            plane = region[:, :, channel]
            if plane.min() < target - 10 or plane.max() > target + 10:
                raise ValueError("Unexpected overlay in the reserved margin")


def check_frame(raw, width, height):
    frame = np.frombuffer(raw, dtype=np.uint8).reshape(height, width, 3)
    check_margins(frame)
    if frame[::8, ::8].min() > 164:
        raise ValueError("Empty picture")
    # HSV sector 63 to 90 degrees, saturation >= 65%, value >= 224.
    g, b = frame[:, :, 1], frame[:, :, 2]
    rgb = frame[(g >= 224) & (b <= 89)]
    r, g, b = rgb.astype(np.int16).T
    if np.any(
        (20 * b <= 7 * g) & (g - b <= 20 * (g - r)) & (20 * (g - r) <= 10 * (g - b))
    ):
        raise ValueError("Fluorescent yellow-green pixel")
