"""Selective per-frame processing. Comparison layout is not part of the timing."""

from __future__ import annotations

from dataclasses import dataclass
import time

import numpy as np

from colorsight.core.color_space import clip_unit, linear_to_srgb_uint8, srgb_uint8_to_linear
from colorsight.core.daltonize import daltonize_linear
from colorsight.core.simulate import simulate_linear_raw
from colorsight.profiles.profile import Profile

MODES = ("original", "simulate", "correct", "compare")


@dataclass(slots=True)
class FrameOutput:
    """RGB uint8 view plus the time spent in the color transform itself.

    ``image`` is the frame to show for original, simulate, and correct.
    For compare, ``image`` is None. The caller lays out ``simulated`` and
    ``corrected`` beside the source frame. Layout time is not in ``process_ms``.

    Severity 0 and strength 0 skip the matrix and return the input pixels.
    A 0% setting therefore does not re-encode sRGB.
    """

    image: np.ndarray | None
    mode: str
    process_ms: float
    clip_fraction: float | None
    simulated: np.ndarray | None = None
    corrected: np.ndarray | None = None


def normalize_mode(mode: str) -> str:
    key = mode.strip().lower()
    aliases = {
        "original": "original",
        "simulate": "simulate",
        "simulation": "simulate",
        "correct": "correct",
        "correction": "correct",
        "adjust": "correct",
        "compare": "compare",
    }
    try:
        return aliases[key]
    except KeyError as exc:
        allowed = ", ".join(MODES)
        raise ValueError(f"알 수 없는 출력 모드입니다: {mode}. 사용할 수 있는 값: {allowed}") from exc


def _require_rgb(rgb: np.ndarray) -> None:
    if rgb.ndim != 3 or rgb.shape[2] != 3 or rgb.dtype != np.uint8:
        raise ValueError("process_frame 입력은 uint8 RGB (H, W, 3) 이어야 합니다.")
    if rgb.shape[0] == 0 or rgb.shape[1] == 0:
        raise ValueError("비어 있는 프레임은 처리할 수 없습니다.")


def process_frame(
    rgb: np.ndarray,
    profile: Profile,
    mode: str = "correct",
    measure_clip: bool = True,
) -> FrameOutput:
    """Transform one RGB uint8 frame.

    ``process_ms`` covers sRGB decoding, matrix multiplication, clipping, and
    sRGB encoding for the work ``mode`` actually needs. Disk IO and window
    drawing are excluded.
    """
    selected = normalize_mode(mode)
    _require_rgb(rgb)
    if selected == "original":
        return FrameOutput(image=rgb, mode=selected, process_ms=0.0, clip_fraction=0.0)

    simulation_is_identity = profile.severity == 0.0
    correction_is_identity = profile.strength == 0.0 or simulation_is_identity
    need_simulation = selected in ("simulate", "compare") and not simulation_is_identity
    need_correction = selected in ("correct", "compare") and not correction_is_identity

    simulated = rgb if simulation_is_identity else None
    corrected = rgb if correction_is_identity else None
    simulation_clip = 0.0
    correction_clip = 0.0
    started = time.perf_counter()
    if need_simulation or need_correction:
        linear = srgb_uint8_to_linear(rgb)
        raw_simulation = simulate_linear_raw(linear, profile.cvd_type, profile.severity)
        if need_simulation:
            simulated_linear, simulation_clip = clip_unit(raw_simulation, measure=measure_clip)
            simulated = linear_to_srgb_uint8(simulated_linear)
        if need_correction:
            corrected_linear, correction_clip = daltonize_linear(
                linear,
                profile.cvd_type,
                profile.severity,
                profile.strength,
                simulated_raw=raw_simulation,
                measure_clip=measure_clip,
            )
            corrected = linear_to_srgb_uint8(corrected_linear)
    elapsed_ms = (time.perf_counter() - started) * 1000.0 if (need_simulation or need_correction) else 0.0

    if selected == "simulate":
        return FrameOutput(
            image=simulated,
            mode=selected,
            process_ms=elapsed_ms,
            clip_fraction=simulation_clip,
            simulated=simulated,
        )
    if selected == "correct":
        return FrameOutput(
            image=corrected,
            mode=selected,
            process_ms=elapsed_ms,
            clip_fraction=correction_clip,
            corrected=corrected,
        )
    return FrameOutput(
        image=None,
        mode="compare",
        process_ms=elapsed_ms,
        clip_fraction=correction_clip,
        simulated=simulated,
        corrected=corrected,
    )
