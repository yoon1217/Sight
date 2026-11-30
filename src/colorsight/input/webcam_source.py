"""Webcam adapter.

``FrameReader`` is the seam a future binocular source would implement.
This module only opens a PC camera. It does not talk to a Quest.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

import cv2
import numpy as np

from colorsight.input.errors import WebcamUnavailableError


class FrameReader(Protocol):
    """One RGB frame at a time."""

    def read(self) -> np.ndarray | None: ...

    def release(self) -> None: ...


def _open_capture(index: int) -> cv2.VideoCapture:
    backend = cv2.CAP_DSHOW if hasattr(cv2, "CAP_DSHOW") else cv2.CAP_ANY
    capture = cv2.VideoCapture(index, backend)
    if capture.isOpened():
        return capture
    capture.release()
    return cv2.VideoCapture(index)


class WebcamSource:
    """Open one local camera. ``release`` is safe to call more than once.

    ``opener`` exists so tests can supply a closed camera without hardware.
    """

    def __init__(self, index: int = 0, opener: Callable[[int], cv2.VideoCapture] | None = None) -> None:
        if index < 0:
            raise WebcamUnavailableError(f"웹캠 번호는 0 이상이어야 합니다: {index}")
        self.index = index
        open_camera = opener or _open_capture
        self._capture = open_camera(index)
        if self._capture is None or not self._capture.isOpened():
            if self._capture is not None:
                self._capture.release()
            raise WebcamUnavailableError(
                f"웹캠 {index}번을 열 수 없습니다. 카메라 연결, 권한, 다른 프로그램의 점유를 확인하세요."
            )
        self._released = False

    def read(self) -> np.ndarray | None:
        if self._released:
            raise WebcamUnavailableError("이미 닫힌 웹캠에서 프레임을 읽었습니다.")
        ok, bgr = self._capture.read()
        if not ok or bgr is None:
            return None
        return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)

    def release(self) -> None:
        if not self._released:
            self._capture.release()
            self._released = True

    def __enter__(self) -> "WebcamSource":
        return self

    def __exit__(self, *args: object) -> None:
        self.release()
