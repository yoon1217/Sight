import numpy as np
import pytest

from colorsight.input.errors import InputError, WebcamUnavailableError
from colorsight.input.image_source import read_rgb_image, write_rgb_image
from colorsight.input.video_source import VideoSource
from colorsight.input.webcam_source import WebcamSource
from colorsight.output.compose import compose_comparison
from colorsight.output.video_writer import VideoSink


def test_png_roundtrip_preserves_rgb(tmp_path):
    image = np.zeros((12, 18, 3), dtype=np.uint8)
    image[:, :, 0] = 12
    image[:, :, 1] = 80
    image[:, :, 2] = 200
    path = tmp_path / "swatch.png"
    write_rgb_image(path, image)
    assert np.array_equal(read_rgb_image(path), image)


def test_missing_and_undecodable_images_fail(tmp_path):
    with pytest.raises(InputError):
        read_rgb_image(tmp_path / "missing.png")
    garbage = tmp_path / "notes.png"
    garbage.write_bytes(b"this is not a png")
    with pytest.raises(InputError):
        read_rgb_image(garbage)


def test_video_roundtrip_keeps_frame_count_and_dominant_channel(tmp_path):
    path = tmp_path / "clip.avi"
    frames = []
    for color in ((220, 20, 20), (20, 180, 40), (20, 40, 200)):
        frame = np.zeros((48, 64, 3), dtype=np.uint8)
        frame[:, :] = color
        frames.append(frame)
    with VideoSink(path, 10, (64, 48)) as sink:
        for frame in frames:
            sink.write_rgb(frame)
        saved = sink.path
    with VideoSource(saved) as video:
        read = []
        while True:
            frame = video.read()
            if frame is None:
                break
            read.append(frame)
    assert len(read) == 3
    assert read[0].shape == (48, 64, 3)
    assert read[0][:, :, 0].mean() > read[0][:, :, 1].mean()
    assert read[2][:, :, 2].mean() > read[2][:, :, 0].mean()


def test_missing_video_fails(tmp_path):
    with pytest.raises(InputError):
        VideoSource(tmp_path / "missing.avi")


def test_closed_webcam_is_reported_without_opening_hardware():
    class Closed:
        def isOpened(self):
            return False

        def release(self):
            self.released = True

    camera = Closed()
    with pytest.raises(WebcamUnavailableError):
        WebcamSource(0, opener=lambda index: camera)
    assert camera.released
    with pytest.raises(WebcamUnavailableError):
        WebcamSource(-1, opener=lambda index: camera)


def test_webcam_adapter_converts_bgr_and_releases():
    class OpenCamera:
        def __init__(self):
            frame = np.zeros((4, 5, 3), dtype=np.uint8)
            frame[:, :, 0] = 10
            frame[:, :, 2] = 200
            self.frames = [frame]
            self.released = False

        def isOpened(self):
            return True

        def read(self):
            if not self.frames:
                return False, None
            return True, self.frames.pop(0)

        def release(self):
            self.released = True

    camera = OpenCamera()
    source = WebcamSource(2, opener=lambda index: camera)
    rgb = source.read()
    assert rgb.shape == (4, 5, 3)
    assert int(rgb[0, 0, 0]) == 200
    assert int(rgb[0, 0, 2]) == 10
    assert source.read() is None
    source.release()
    source.release()
    assert camera.released
    with pytest.raises(WebcamUnavailableError):
        source.read()


def test_comparison_strip_is_wider_than_one_panel():
    panel = np.full((8, 10, 3), 30, dtype=np.uint8)
    strip = compose_comparison(panel, panel, panel)
    assert strip.shape[0] > panel.shape[0]
    assert strip.shape[1] > panel.shape[1] * 2
