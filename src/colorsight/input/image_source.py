"""Image files. OpenCV is confined to this adapter; the color core stays RGB."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from colorsight.input.errors import InputError


def read_rgb_image(path: str | Path) -> np.ndarray:
    """Read an image as RGB uint8. Unicode paths are supported on Windows."""
    target = Path(path)
    if not target.is_file():
        raise InputError(f"이미지 파일을 찾을 수 없습니다: {target}")
    try:
        encoded = np.fromfile(target, dtype=np.uint8)
    except OSError as exc:
        raise InputError(f"이미지 파일을 열 수 없습니다: {target}") from exc
    if encoded.size == 0:
        raise InputError(f"이미지 파일이 비어 있습니다: {target}")
    bgr = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
    if bgr is None:
        raise InputError(f"이미지로 디코딩할 수 없습니다: {target}")
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def write_rgb_image(path: str | Path, rgb: np.ndarray) -> None:
    """Write an RGB uint8 image. The parent directory is created when missing."""
    if rgb.ndim != 3 or rgb.shape[2] != 3 or rgb.dtype != np.uint8:
        raise InputError("저장할 이미지는 uint8 RGB 이어야 합니다.")
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    suffix = target.suffix.lower() or ".png"
    if suffix not in {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}:
        raise InputError(f"지원하지 않는 이미지 확장자입니다: {suffix}")
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    ok, encoded = cv2.imencode(suffix, bgr)
    if not ok:
        raise InputError(f"이미지를 인코딩할 수 없습니다: {target}")
    try:
        encoded.tofile(target)
    except OSError as exc:
        raise InputError(f"이미지를 저장할 수 없습니다: {target}") from exc
