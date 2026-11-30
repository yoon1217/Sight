"""Color-vision deficiency simulation.

The transform is the single matrix multiplication in Machado, Oliveira, and
Fernandes (2009), applied to linear RGB. Severity 0 leaves the color unchanged.
Severity 1 uses the authors' dichromacy matrix. This is a model of how a
standard observer with typical color vision might illustrate a deficiency.
It is not a measurement of a particular person.
"""

from __future__ import annotations

import numpy as np

from colorsight.core.color_space import apply_matrix, clip_unit
from colorsight.core.matrices import simulation_matrix


def simulate_linear(linear_rgb: np.ndarray, cvd_type: str, severity: float) -> tuple[np.ndarray, float | None]:
    """Simulate ``cvd_type`` at ``severity`` (0–1). Returns clipped linear RGB and clip fraction.

    The clip fraction counts pixels whose pre-clip result left [0, 1]. Display
    encoding must not see those out-of-gamut values. Daltonization uses the
    unclipped matrix result separately so clipping does not erase the error signal.
    """
    matrix = simulation_matrix(cvd_type, severity)
    raw = apply_matrix(linear_rgb, matrix)
    clipped, fraction = clip_unit(raw)
    return clipped, fraction


def simulate_linear_raw(linear_rgb: np.ndarray, cvd_type: str, severity: float) -> np.ndarray:
    """Unclipped linear simulation, used only to form the daltonization error."""
    return apply_matrix(linear_rgb, simulation_matrix(cvd_type, severity))
