"""Values a GPU shader must use so it matches the PC color path.

The Quest camera is not read here. This module only freezes the matrices,
strength, and mode integer that `ColorSightCamera.shader` expects.
"""

from __future__ import annotations

import numpy as np

from colorsight.core.color_space import (
    apply_matrix,
    clip_unit,
    linear_to_srgb,
    srgb_to_linear,
)
from colorsight.core.matrices import shift_matrix, simulation_matrix
from colorsight.core.pipeline import normalize_mode
from colorsight.profiles.profile import Profile

# ColorSightCamera.shader branches on these integers.
SHADER_MODES = {"original": 0, "simulate": 1, "correct": 2}


def shader_uniforms(profile: Profile, mode: str = "correct") -> dict:
    """JSON object consumed by `ColorSightMaterialSetup.FromJson`."""
    selected = normalize_mode(mode)
    if selected not in SHADER_MODES:
        raise ValueError("셰이더 모드는 original, simulate, correct 만 내보낼 수 있습니다. compare는 화면 배치입니다.")
    return {
        "format_version": 1,
        "cvd_type": profile.cvd_type,
        "severity_percent": profile.severity_percent,
        "strength_percent": profile.strength_percent,
        "sim": _row_major(simulation_matrix(profile.cvd_type, profile.severity)),
        "shift": _row_major(shift_matrix(profile.cvd_type)),
        "strength": float(np.float32(profile.strength)),
        "mode": SHADER_MODES[selected],
    }


def shade_like_gpu(rgb: np.ndarray, profile: Profile, mode: str = "correct") -> np.ndarray:
    """Run the shader's per-pixel order on the CPU with the IEC formula, not the lookup tables.

    Unity has not executed this. The automated test only checks that the formula
    stays within one code value of `process_frame`.
    """
    selected = normalize_mode(mode)
    if selected == "compare":
        raise ValueError("compare는 셰이더 모드가 아닙니다.")
    if rgb.ndim != 3 or rgb.shape[2] != 3 or rgb.dtype != np.uint8:
        raise ValueError("shade_like_gpu 입력은 uint8 RGB 이어야 합니다.")
    if selected == "original":
        return rgb.copy()
    uniforms = shader_uniforms(profile, selected)
    sim = np.asarray(uniforms["sim"], dtype=np.float32).reshape(3, 3)
    linear = srgb_to_linear(rgb.astype(np.float32) / np.float32(255.0))
    simulated = apply_matrix(linear, sim)
    if selected == "simulate":
        clipped, _ = clip_unit(simulated, measure=False)
        return _encode_like_shader(clipped)
    shift = np.asarray(uniforms["shift"], dtype=np.float32).reshape(3, 3)
    corrected = linear + np.float32(uniforms["strength"]) * apply_matrix(linear - simulated, shift)
    clipped, _ = clip_unit(corrected, measure=False)
    return _encode_like_shader(clipped)


def _encode_like_shader(linear: np.ndarray) -> np.ndarray:
    encoded = linear_to_srgb(linear)
    quantized = np.rint(np.asarray(encoded, dtype=np.float32) * np.float32(255.0))
    return np.clip(quantized, 0, 255).astype(np.uint8)


def _row_major(matrix: np.ndarray) -> list[float]:
    values = np.asarray(matrix, dtype=np.float32).reshape(-1)
    return [float(value) for value in values]
