"""Comparison strips. Labels use the OpenCV Latin font, so they stay ASCII."""

from __future__ import annotations

import cv2
import numpy as np


def compose_comparison(
    original: np.ndarray,
    simulated: np.ndarray,
    corrected: np.ndarray,
) -> np.ndarray:
    """Place original, simulation, and recoloring side by side with a label bar."""
    panels = (original, simulated, corrected)
    _require_same_shape(panels)
    height, width = original.shape[:2]
    gap = 4
    bar = 28
    canvas_width = width * 3 + gap * 2
    canvas = np.full((height + bar, canvas_width, 3), 255, dtype=np.uint8)
    labels = ("original", "simulation", "recolored")
    for index, panel in enumerate(panels):
        x = index * (width + gap)
        canvas[bar:, x : x + width] = panel
        cv2.putText(
            canvas,
            labels[index],
            (x + 8, 20),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (20, 20, 20),
            1,
            cv2.LINE_AA,
        )
    return canvas


def draw_hud(rgb: np.ndarray, lines: list[str], *, inplace: bool = False) -> np.ndarray:
    """Draw an ASCII status block in the top-left corner.

    ``inplace`` reuses the caller's array. The webcam loop uses that so a
    preview frame is not copied twice before it reaches the window.
    """
    canvas = rgb if inplace else rgb.copy()
    y = 22
    for line in lines:
        cv2.putText(
            canvas,
            line,
            (8, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (0, 0, 0),
            3,
            cv2.LINE_AA,
        )
        cv2.putText(
            canvas,
            line,
            (8, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )
        y += 22
    return canvas


def _require_same_shape(panels: tuple[np.ndarray, ...]) -> None:
    shape = panels[0].shape
    for panel in panels:
        if panel.shape != shape or panel.dtype != np.uint8:
            raise ValueError("비교 이미지는 같은 크기의 uint8 RGB 여야 합니다.")
