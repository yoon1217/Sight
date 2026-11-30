"""Daltonization, kept separate from simulation.

Fidaner, Lin, and Ozguven (2005) define the method as:

1. Simulate the deficiency.
2. error = original - simulated. That is the contrast the simulation removed.
3. Multiply the error by a fixed redistribution matrix so the removed contrast
   is pushed into channels that type still uses.
4. Add the redistributed error to the original image.

This package runs steps 1–4 in linear RGB. Fidaner's demo did not decode sRGB;
that difference is intentional and is documented in docs/algorithm_references.md.
``strength`` (0–1) scales the added term. It does not replace the published 0.7
weight inside the redistribution matrix.

The result is a recoloring intended to make some confusable pairs easier to
tell apart under the same simulation. It is not a restoration of typical color
vision, and this package does not treat it as a clinical outcome.
"""

from __future__ import annotations

import numpy as np

from colorsight.core.color_space import apply_matrix, clip_unit
from colorsight.core.matrices import shift_matrix
from colorsight.core.simulate import simulate_linear_raw


def daltonize_linear(
    linear_rgb: np.ndarray,
    cvd_type: str,
    severity: float,
    strength: float,
    simulated_raw: np.ndarray | None = None,
    measure_clip: bool = True,
) -> tuple[np.ndarray, float | None]:
    """Return clipped linear RGB and the fraction of pixels clipped to [0, 1]."""
    if not np.isfinite(strength) or strength < 0.0 or strength > 1.0:
        raise ValueError("strength는 0 이상 1 이하여야 합니다.")
    if simulated_raw is None:
        simulated_raw = simulate_linear_raw(linear_rgb, cvd_type, severity)
    error = linear_rgb - simulated_raw
    shifted = apply_matrix(error, shift_matrix(cvd_type))
    corrected = linear_rgb + np.float32(strength) * shifted
    return clip_unit(corrected, measure=measure_clip)
