"""Model-only separation numbers.

These distances describe this simulation, not a person's performance.
A larger distance after recoloring means the model paints the pair farther
apart. It is not evidence that a viewer will name the colors more accurately.
"""

from __future__ import annotations

import numpy as np

from colorsight.core.pipeline import process_frame
from colorsight.profiles.profile import Profile


CONFUSION_PAIRS = {
    # Chosen in this repository on a 51-step RGB grid: large original distance
    # and small Machado severity-1 distance. They are diagnostic examples,
    # not a published plate test.
    "protan": ((0, 102, 255), (255, 0, 255)),
    "deutan": ((0, 204, 0), (255, 0, 51)),
    "tritan": ((0, 153, 0), (102, 0, 255)),
}


def rgb_distance(left: np.ndarray, right: np.ndarray) -> float:
    return float(np.linalg.norm(left.astype(np.float64) - right.astype(np.float64)))


def pair_separation(profile: Profile, left: tuple[int, int, int], right: tuple[int, int, int]) -> dict[str, float]:
    """Compare one pair as original, simulated, and recolored-then-simulated."""
    left_pixel = _pixel(left)
    right_pixel = _pixel(right)
    simulated_left = process_frame(left_pixel, profile, "simulate").image
    simulated_right = process_frame(right_pixel, profile, "simulate").image
    recolored_left = process_frame(left_pixel, profile, "correct").image
    recolored_right = process_frame(right_pixel, profile, "correct").image
    seen_left = process_frame(recolored_left, profile, "simulate").image
    seen_right = process_frame(recolored_right, profile, "simulate").image
    return {
        "original_rgb_distance": rgb_distance(left_pixel, right_pixel),
        "simulated_rgb_distance": rgb_distance(simulated_left, simulated_right),
        "recolored_then_simulated_rgb_distance": rgb_distance(seen_left, seen_right),
    }


def _pixel(color: tuple[int, int, int]) -> np.ndarray:
    return np.array([[color]], dtype=np.uint8)
