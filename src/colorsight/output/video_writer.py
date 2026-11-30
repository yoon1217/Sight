"""Video writing.

MPEG-4 is attempted when the requested name ends in .mp4. If that encoder
is not available, the writer falls back to MJPG in an .avi file and records
the path it actually opened. Call ``release`` after the last frame.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from colorsight.input.errors import InputError


class VideoSink:
    def __init__(self, path: str | Path, fps: float, frame_size: tuple[int, int]) -> None:
        requested = Path(path)
        requested.parent.mkdir(parents=True, exist_ok=True)
        width, height = frame_size
        if width <= 0 or height <= 0:
            raise InputError("동영상 출력 크기가 올바르지 않습니다.")
        if fps <= 0:
            fps = 30.0
        self.fps = float(fps)
        self.frame_size = (width, height)
        self.fell_back = False
        candidates: list[tuple[Path, str]] = []
        if requested.suffix.lower() in {".mp4", ".mov"}:
            candidates.append((requested, "mp4v"))
            candidates.append((requested.with_suffix(".avi"), "MJPG"))
        else:
            target = requested if requested.suffix.lower() == ".avi" else requested.with_suffix(".avi")
            candidates.append((target, "MJPG"))

        self._writer: cv2.VideoWriter | None = None
        self.path = requested
        self.codec = ""
        for index, (target, codec) in enumerate(candidates):
            fourcc = cv2.VideoWriter_fourcc(*codec)
            writer = cv2.VideoWriter(str(target), fourcc, self.fps, (width, height))
            if writer.isOpened():
                self._writer = writer
                self.path = target
                self.codec = codec
                self.fell_back = index > 0
                return
            writer.release()
        raise InputError(f"동영상 파일을 만들 수 없습니다: {requested}")

    def write_rgb(self, rgb: np.ndarray) -> None:
        if self._writer is None:
            raise InputError("이미 닫힌 동영상에 프레임을 썼습니다.")
        if rgb.ndim != 3 or rgb.shape[2] != 3 or rgb.dtype != np.uint8:
            raise InputError("동영상 프레임은 uint8 RGB 이어야 합니다.")
        if (rgb.shape[1], rgb.shape[0]) != self.frame_size:
            raise InputError(
                f"프레임 크기가 출력과 다릅니다. 기대값 {self.frame_size[0]}x{self.frame_size[1]}, "
                f"실제 {rgb.shape[1]}x{rgb.shape[0]}"
            )
        self._writer.write(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))

    def release(self) -> None:
        if self._writer is not None:
            self._writer.release()
            self._writer = None

    def __enter__(self) -> "VideoSink":
        return self

    def __exit__(self, *args: object) -> None:
        self.release()
