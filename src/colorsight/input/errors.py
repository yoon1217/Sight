"""Input failures. Callers release cameras and writers in ``finally`` blocks."""


class ColorSightError(Exception):
    """Base error for recoverable ColorSight failures."""


class InputError(ColorSightError):
    """A file or frame cannot be read."""


class WebcamUnavailableError(InputError):
    """No usable webcam was opened. The rest of the PC MVP still runs."""
