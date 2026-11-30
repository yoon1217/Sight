"""Repeatable wall-clock samples for a single callable."""

from __future__ import annotations

from collections.abc import Callable
import time

import numpy as np


def measure_repeats(fn: Callable[[], object], repeats: int = 30, warmup: int = 3) -> dict[str, float | int]:
    """Warm up ``fn``, then record wall-clock samples in milliseconds."""
    if repeats < 1:
        raise ValueError("repeats는 1 이상이어야 합니다.")
    if warmup < 0:
        raise ValueError("warmup은 0 이상이어야 합니다.")
    for _ in range(warmup):
        fn()
    samples = np.empty(repeats, dtype=np.float64)
    for index in range(repeats):
        started = time.perf_counter()
        fn()
        samples[index] = (time.perf_counter() - started) * 1000.0
    median = float(np.median(samples))
    return {
        "repeats": int(repeats),
        "warmup": int(warmup),
        "mean_ms": float(samples.mean()),
        "median_ms": median,
        "min_ms": float(samples.min()),
        "max_ms": float(samples.max()),
        "fps_from_median": (1000.0 / median) if median > 0.0 else 0.0,
    }


def synthetic_frame(width: int = 1280, height: int = 720) -> np.ndarray:
    """Deterministic RGB frame for benchmarks. Not a photograph."""
    x = np.linspace(0, 255, width, dtype=np.float64)
    y = np.linspace(0, 255, height, dtype=np.float64)
    grid_x = np.broadcast_to(x, (height, width))
    grid_y = np.broadcast_to(y[:, None], (height, width))
    red = grid_x
    green = grid_y
    blue = (grid_x * 0.35 + grid_y * 0.65) % 256.0
    return np.stack((red, green, blue), axis=-1).astype(np.uint8)
