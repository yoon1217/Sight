"""sRGB transfer function from IEC 61966-2-1:1999.

Encoded sRGB code values are not light intensities. Cone-based models,
including Machado, Oliveira, and Fernandes (2009), are defined on amounts
of light. Simulation and daltonization therefore decode sRGB first and
encode only the final display value.

The per-pixel path uses lookup tables of that same formula: 256 entries
from uint8 code values, and 65536 entries from linear light back to uint8.
The tables do not introduce a second transfer curve. Pixel math is float32,
which is the precision a GPU shader will use. Published matrix text stays
in ``matrices.py`` until the multiply casts it.
"""

from __future__ import annotations

import numpy as np

# IEC 61966-2-1:1999
_SRGB_DECODE_THRESHOLD = np.float32(0.04045)
_SRGB_ENCODE_THRESHOLD = np.float32(0.0031308)
_SRGB_LINEAR_SLOPE = np.float32(12.92)
_SRGB_OFFSET = np.float32(0.055)
_SRGB_SCALE = np.float32(1.055)
_SRGB_GAMMA = np.float32(2.4)
_INV_SLOPE = np.float32(1.0 / 12.92)
_INV_SCALE = np.float32(1.0 / 1.055)
_INV_GAMMA = np.float32(1.0 / 2.4)
_ENCODE_LEVELS = 65536


def srgb_to_linear(encoded: np.ndarray) -> np.ndarray:
    """Decode sRGB channel values in [0, 1] with the IEC piecewise formula."""
    encoded = np.asarray(encoded, dtype=np.float32)
    return np.where(
        encoded <= _SRGB_DECODE_THRESHOLD,
        encoded * _INV_SLOPE,
        np.power((encoded + _SRGB_OFFSET) * _INV_SCALE, _SRGB_GAMMA),
    )


def linear_to_srgb(linear: np.ndarray) -> np.ndarray:
    """Encode linear light in [0, 1] with the IEC piecewise formula."""
    linear = np.asarray(linear, dtype=np.float32)
    return np.where(
        linear <= _SRGB_ENCODE_THRESHOLD,
        linear * _SRGB_LINEAR_SLOPE,
        _SRGB_SCALE * np.power(linear, _INV_GAMMA) - _SRGB_OFFSET,
    )


def _build_decode_lut() -> np.ndarray:
    codes = np.arange(256, dtype=np.float32) / np.float32(255.0)
    return srgb_to_linear(codes).astype(np.float32, copy=False)


def _build_encode_lut() -> np.ndarray:
    linear = np.linspace(0.0, 1.0, _ENCODE_LEVELS, dtype=np.float32)
    encoded = linear_to_srgb(linear)
    return np.clip(np.rint(encoded * np.float32(255.0)), 0, 255).astype(np.uint8)


_DECODE_LUT = _build_decode_lut()
_ENCODE_LUT = _build_encode_lut()


def srgb_uint8_to_linear(image: np.ndarray) -> np.ndarray:
    """Decode an RGB uint8 image to linear RGB in [0, 1], float32."""
    if image.ndim != 3 or image.shape[2] != 3:
        raise ValueError("RGB 이미지는 (H, W, 3) 이어야 합니다.")
    if image.dtype != np.uint8:
        raise ValueError("입력 이미지는 uint8 RGB 이어야 합니다.")
    return _DECODE_LUT[image]


def linear_to_srgb_uint8(linear: np.ndarray) -> np.ndarray:
    """Encode clipped linear RGB to uint8 sRGB through the IEC lookup table."""
    clipped = np.clip(np.asarray(linear, dtype=np.float32), 0.0, 1.0)
    index = (clipped * np.float32(_ENCODE_LEVELS - 1)).astype(np.int32)
    np.minimum(index, _ENCODE_LEVELS - 1, out=index)
    return _ENCODE_LUT[index]


def apply_matrix(image: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    """Apply a 3x3 matrix to the last axis. ``matrix`` multiplies a column vector."""
    matrix = np.asarray(matrix, dtype=np.float32)
    if matrix.shape != (3, 3):
        raise ValueError("변환 행렬은 3x3 이어야 합니다.")
    shaped = np.asarray(image, dtype=np.float32)
    transformed = shaped.reshape(-1, 3) @ matrix.T
    return transformed.reshape(shaped.shape)


def clip_unit(image: np.ndarray, measure: bool = True) -> tuple[np.ndarray, float | None]:
    """Clip the last axis to [0, 1].

    When ``measure`` is false, the fraction is None. Counting out-of-gamut
    pixels is a separate pass and is not part of the realtime path.
    """
    image = np.asarray(image, dtype=np.float32)
    fraction: float | None = None
    if measure:
        outside = np.any((image < 0.0) | (image > 1.0), axis=-1)
        fraction = float(np.count_nonzero(outside)) / float(outside.size) if outside.size else 0.0
    return np.clip(image, 0.0, 1.0), fraction
