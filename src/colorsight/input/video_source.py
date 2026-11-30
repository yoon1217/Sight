"""Local video files. Frames are RGB uint8 so the color core never sees BGR."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from colorsight.input.errors import InputError


class VideoSource:
    """Read frames from a local video. Always call ``release``."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        if not self.path.is_file():
            raise InputError(f"동영상 파일을 찾을 수 없습니다: {self.path}")
        self._capture = cv2.VideoCapture(str(self.path))
        if not self._capture.isOpened():
            self._capture.release()
            raise InputError(f"동영상을 열 수 없습니다: {self.path}")

    @property
    def fps(self) -> float:
        value = float(self._capture.get(cv2.CAP_PROP_FPS) or 0.0)
        return value if value > 0 else 0.0

    @property
    def frame_size(self) -> tuple[int, int]:
        width = int(self._capture.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(self._capture.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        return width, height

    def read(self) -> np.ndarray | None:
        ok, bgr = self._capture.read()
        if not ok or bgr is None:
            return None
        if bgr.ndim == 2:
            bgr = cv2.cvtColor(bgr, cv2.COLOR_GRAY2BGR)
        return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)

    def release(self) -> None:
        self._capture.release()

    def __enter__(self) -> "VideoSource":
        return self

    def __exit__(self, *args: object) -> None:
        self.release()
