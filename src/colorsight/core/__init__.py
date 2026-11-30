"""Color transforms. Camera and file IO stay outside this package.

Import concrete modules directly, for example ``colorsight.core.pipeline``.
The lazy names below avoid importing the pipeline while ``matrices`` is loading.
"""

from __future__ import annotations

__all__ = ["FrameOutput", "process_frame"]


def __getattr__(name: str):
    if name in {"FrameOutput", "process_frame"}:
        from colorsight.core import pipeline

        return getattr(pipeline, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
