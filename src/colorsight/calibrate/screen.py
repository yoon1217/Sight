"""Static match screen. Labels stay ASCII because OpenCV cannot draw Hangul."""

from __future__ import annotations

import cv2
import numpy as np

_BACKGROUND = (118, 118, 118)


def render_match_frame(
    left: tuple[int, int, int],
    right: tuple[int, int, int],
    lines: list[str],
    *,
    swap: bool = False,
) -> np.ndarray:
    """Draw two large patches and a short ASCII instruction block."""
    if swap:
        left, right = right, left
    canvas = np.empty((600, 960, 3), dtype=np.uint8)
    canvas[:] = _BACKGROUND
    patch = 240
    gap = 64
    x0 = (canvas.shape[1] - (patch * 2 + gap)) // 2
    y0 = 48
    canvas[y0 : y0 + patch, x0 : x0 + patch] = left
    x1 = x0 + patch + gap
    canvas[y0 : y0 + patch, x1 : x1 + patch] = right
    for index, line in enumerate(lines):
        cv2.putText(
            canvas,
            line,
            (48, 340 + index * 36),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (20, 20, 20),
            2,
            cv2.LINE_AA,
        )
    return canvas
