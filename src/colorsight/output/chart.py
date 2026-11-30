"""Color chart used as a local sample. The swatches are generated, not photographed."""

from __future__ import annotations

import cv2
import numpy as np

SWATCHES: tuple[tuple[str, tuple[int, int, int]], ...] = (
    ("black", (0, 0, 0)),
    ("gray", (128, 128, 128)),
    ("white", (255, 255, 255)),
    ("red", (220, 30, 30)),
    ("green", (30, 160, 40)),
    ("blue", (30, 60, 200)),
    ("yellow", (240, 220, 40)),
    ("cyan", (20, 180, 180)),
    ("magenta", (200, 40, 180)),
    ("orange", (255, 140, 0)),
    ("brown", (120, 70, 30)),
    ("purple", (110, 40, 170)),
)


def make_color_chart(cell: int = 96) -> np.ndarray:
    """RGB uint8 grid. Labels are ASCII because OpenCV's built-in font is Latin."""
    columns = 6
    rows = 2
    label = 24
    width = columns * cell
    height = rows * (cell + label)
    canvas = np.full((height, width, 3), 245, dtype=np.uint8)
    for index, (name, color) in enumerate(SWATCHES):
        column = index % columns
        row = index // columns
        x = column * cell
        y = row * (cell + label)
        canvas[y + label : y + label + cell, x : x + cell] = color
        cv2.putText(
            canvas,
            name,
            (x + 8, y + 16),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (20, 20, 20),
            1,
            cv2.LINE_AA,
        )
    return canvas
