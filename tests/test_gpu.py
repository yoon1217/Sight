import numpy as np

from colorsight.benchmarks.timing import synthetic_frame
from colorsight.core.pipeline import process_frame
from colorsight.core.shader_contract import shade_like_gpu
from colorsight.gpu.recolor import recolor_image
from colorsight.profiles.profile import Profile


def test_gpu_original_matches_bytes_on_an_odd_width():
    image = synthetic_frame(13, 9)
    output, _elapsed, renderer = recolor_image(image, Profile("deutan", 100, 80), "original")
    assert renderer
    assert np.array_equal(output, image)


def test_gpu_recolor_stays_within_one_code_of_the_cpu():
    image = synthetic_frame(96, 64)
    profile = Profile("deutan", 100, 80)
    for mode in ("simulate", "correct"):
        gpu, _elapsed, _renderer = recolor_image(image, profile, mode)
        cpu = process_frame(image, profile, mode).image
        formula = shade_like_gpu(image, profile, mode)
        assert np.max(np.abs(gpu.astype(np.int16) - cpu.astype(np.int16))) <= 1
        assert np.max(np.abs(gpu.astype(np.int16) - formula.astype(np.int16))) <= 1


def test_gpu_compare_is_wider_than_the_source():
    image = np.zeros((8, 10, 3), dtype=np.uint8)
    image[:, :] = (180, 40, 90)
    output, elapsed, renderer = recolor_image(image, Profile("protan", 100, 100), "compare")
    assert renderer
    assert elapsed >= 0.0
    assert output.shape[1] > image.shape[1]
