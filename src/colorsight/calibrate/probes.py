"""Confusion-axis color pairs for one display match.

The search direction is the smallest right singular vector of the published
Machado severity-1 matrix, with the sRGB luma axis removed so the person is
not matching brightness. sRGB luma uses the IEC 61966-2-1 / Rec. 709 weights.
The pair itself is chosen by simulation distance, not by a new fitted model.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from colorsight.core.color_space import (
    apply_matrix,
    linear_to_srgb_uint8,
    srgb_uint8_to_linear,
)
from colorsight.core.matrices import normalize_cvd_type, simulation_matrix

# Two sRGB triples this close after simulation are treated as the same color
# while picking a probe. This is a search tolerance, not a measured JND.
_SIMILAR_DISTANCE = 14.0
_LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float64)

_TABLES: dict[str, dict[int, "Probe"]] = {}


@dataclass(frozen=True)
class Probe:
    severity_percent: int
    left: tuple[int, int, int]
    right: tuple[int, int, int]
    original_distance: float
    simulated_distance: float


def confusion_axis(cvd_type: str) -> np.ndarray:
    """Unit linear-RGB direction this deficiency changes least, without luma."""
    matrix = simulation_matrix(cvd_type, 1.0)
    _values, _singular, axes = np.linalg.svd(matrix)
    direction = axes[-1].astype(np.float64)
    direction = direction - _LUMA * (float(np.dot(_LUMA, direction)) / float(np.dot(_LUMA, _LUMA)))
    return direction / np.linalg.norm(direction)


def probe(cvd_type: str, severity_percent: int) -> Probe:
    """Return the cached pair whose simulation collapses near ``severity_percent``."""
    kind = normalize_cvd_type(cvd_type)
    table = _TABLES.get(kind)
    if table is None:
        table = _build_table(kind)
        _TABLES[kind] = table
    level = int(np.clip(int(severity_percent), 1, 100))
    return table[level]


def _build_table(cvd_type: str) -> dict[int, Probe]:
    anchors, shifted, shifted_linear = _candidates(cvd_type)
    anchor_linear = srgb_uint8_to_linear(anchors.reshape(1, -1, 3))[0]
    original = np.linalg.norm(anchors.astype(np.float32)[:, None, :] - shifted.astype(np.float32), axis=2)

    table: dict[int, Probe] = {}
    previous = 0.0
    previous_probe: Probe | None = None
    for level in range(1, 101):
        matrix = simulation_matrix(cvd_type, level / 100.0).astype(np.float32)
        seen_anchor = linear_to_srgb_uint8(np.clip(apply_matrix(anchor_linear, matrix), 0.0, 1.0))
        seen_shifted = linear_to_srgb_uint8(np.clip(apply_matrix(shifted_linear, matrix), 0.0, 1.0))
        simulated = np.linalg.norm(
            seen_anchor[:, None, :].astype(np.float32) - seen_shifted.astype(np.float32),
            axis=2,
        )
        floor = max(8.0, previous - 0.5)
        usable = (simulated <= _SIMILAR_DISTANCE) & (original >= floor)
        if not np.any(usable):
            usable = (simulated <= _SIMILAR_DISTANCE + 8.0) & (original >= floor)
        if not np.any(usable):
            if previous_probe is None:
                raise RuntimeError(f"{cvd_type} {level}%에서 혼동축 색쌍을 만들지 못했습니다.")
            table[level] = Probe(
                level,
                previous_probe.left,
                previous_probe.right,
                previous_probe.original_distance,
                previous_probe.simulated_distance,
            )
            continue
        score = np.where(usable, original, -1.0)
        index = int(np.argmax(score))
        row, column = divmod(index, score.shape[1])
        chosen = Probe(
            severity_percent=level,
            left=_triple(anchors[row]),
            right=_triple(shifted[row, column]),
            original_distance=float(original[row, column]),
            simulated_distance=float(simulated[row, column]),
        )
        table[level] = chosen
        previous = chosen.original_distance
        previous_probe = chosen
    return table


def _candidates(cvd_type: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    levels = (40, 90, 128, 170, 210)
    blue_levels = (40, 90, 140, 200)
    anchors = np.array([(red, green, blue) for red in levels for green in levels for blue in blue_levels], dtype=np.uint8)
    linear = srgb_uint8_to_linear(anchors.reshape(1, -1, 3))[0].astype(np.float64)
    axis = confusion_axis(cvd_type)
    steps = np.linspace(0.02, 1.15, 36, dtype=np.float64)
    positive = linear[:, None, :] + steps[None, :, None] * axis
    negative = linear[:, None, :] - steps[None, :, None] * axis
    shifted_linear = np.clip(np.concatenate([positive, negative], axis=1), 0.0, 1.0).astype(np.float32)
    shifted = linear_to_srgb_uint8(shifted_linear)
    return anchors, shifted, shifted_linear


def _triple(color: np.ndarray) -> tuple[int, int, int]:
    return int(color[0]), int(color[1]), int(color[2])
