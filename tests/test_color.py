import numpy as np
import pytest

from colorsight.core.color_space import linear_to_srgb_uint8, srgb_to_linear, srgb_uint8_to_linear
from colorsight.core.matrices import CVD_TYPES, shift_matrix, simulation_matrix
from colorsight.core.pipeline import process_frame
from colorsight.profiles.profile import Profile


def test_srgb_roundtrip_stays_within_one_code_value():
    ramp = np.arange(256, dtype=np.uint8)
    image = np.stack((ramp, ramp, ramp), axis=1).reshape(16, 16, 3)
    encoded = linear_to_srgb_uint8(srgb_uint8_to_linear(image))
    assert np.max(np.abs(encoded.astype(np.int16) - image.astype(np.int16))) <= 1


def test_srgb_black_and_white_are_exact():
    black = srgb_to_linear(np.array([0.0, 0.0, 0.0]))
    white = srgb_to_linear(np.array([1.0, 1.0, 1.0]))
    assert np.all(black == 0.0)
    assert np.allclose(white, 1.0)


def test_published_dichromacy_coefficients_are_unchanged():
    protan = simulation_matrix("protan", 1.0)
    deutan = simulation_matrix("deutan", 1.0)
    tritan = simulation_matrix("tritan", 1.0)
    assert protan[0, 0] == pytest.approx(0.152286)
    assert protan[0, 1] == pytest.approx(1.052583)
    assert protan[2, 2] == pytest.approx(1.051998)
    assert deutan[1, 0] == pytest.approx(0.280085)
    assert deutan[0, 1] == pytest.approx(0.860646)
    assert tritan[0, 0] == pytest.approx(1.255528)
    assert tritan[2, 2] == pytest.approx(0.303900)
    assert simulation_matrix("tritanopia", 0.5)[0, 0] == pytest.approx(1.017277)


def test_severity_knots_are_not_reinterpolated():
    knot = simulation_matrix("deutan", 0.8)
    neighbor = simulation_matrix("deutan", 0.9)
    midpoint = simulation_matrix("deutan", 0.85)
    assert midpoint == pytest.approx(0.5 * (knot + neighbor))
    assert simulation_matrix("protan", 0.0) == pytest.approx(np.eye(3))


def test_matrix_copies_do_not_change_the_table():
    matrix = shift_matrix("protan")
    matrix[1, 0] = 9.0
    assert shift_matrix("protan")[1, 0] == pytest.approx(0.7)
    assert shift_matrix("deutan")[0, 1] == pytest.approx(0.7)
    assert shift_matrix("tritan")[0, 2] == pytest.approx(0.7)


def test_unknown_type_and_out_of_range_severity_are_rejected():
    with pytest.raises(ValueError):
        simulation_matrix("rod", 1.0)
    with pytest.raises(ValueError):
        simulation_matrix("protan", 1.1)
    with pytest.raises(ValueError):
        simulation_matrix("protan", float("nan"))


def test_published_rows_still_sum_near_one():
    for kind in CVD_TYPES:
        for step in range(11):
            row_sums = simulation_matrix(kind, step / 10.0).sum(axis=1)
            assert row_sums == pytest.approx(np.ones(3), abs=1.5e-3)


def test_zero_controls_do_not_change_pixels():
    image = np.array([[[10, 20, 30], [255, 0, 128], [0, 0, 0], [128, 128, 128]]], dtype=np.uint8)
    unchanged_severity = process_frame(image, Profile("deutan", 0, 100), "simulate").image
    unchanged_strength = process_frame(image, Profile("protan", 80, 0), "correct").image
    assert np.array_equal(unchanged_severity, image)
    assert np.array_equal(unchanged_strength, image)


def test_protan_simulation_darkens_pure_red_and_clips_pure_blue():
    red = np.array([[[255, 0, 0]]], dtype=np.uint8)
    blue = np.array([[[0, 0, 255]]], dtype=np.uint8)
    profile = Profile("protan", 100, 100)
    red_out = process_frame(red, profile, "simulate")
    blue_out = process_frame(blue, profile, "simulate")
    assert _luminance(red_out.image) < _luminance(red)
    assert blue_out.clip_fraction == 1.0
    assert blue_out.image.dtype == np.uint8


def test_deutan_simulation_pulls_red_and_green_closer():
    red = np.array([[[220, 30, 30]]], dtype=np.uint8)
    green = np.array([[[30, 160, 40]]], dtype=np.uint8)
    profile = Profile("deutan", 100, 100)
    simulated_red = process_frame(red, profile, "simulate").image
    simulated_green = process_frame(green, profile, "simulate").image
    before = np.linalg.norm(red.astype(np.float64) - green.astype(np.float64))
    after = np.linalg.norm(simulated_red.astype(np.float64) - simulated_green.astype(np.float64))
    assert after < before


def test_higher_strength_moves_farther_until_clipping_is_considered():
    image = np.array([[[180, 80, 60]]], dtype=np.uint8)
    mild = process_frame(image, Profile("deutan", 100, 30), "correct").image.astype(np.float64)
    strong = process_frame(image, Profile("deutan", 100, 60), "correct").image.astype(np.float64)
    mild_distance = np.linalg.norm(mild - image.astype(np.float64))
    strong_distance = np.linalg.norm(strong - image.astype(np.float64))
    assert strong_distance > mild_distance


def test_compare_returns_both_panels_without_a_single_image():
    image = np.array([[[20, 30, 40]]], dtype=np.uint8)
    result = process_frame(image, Profile("tritan", 100, 50), "compare")
    assert result.image is None
    assert result.simulated is not None and result.corrected is not None
    assert result.simulated.shape == image.shape
    assert result.corrected.shape == image.shape


def test_recoloring_increases_model_distance_on_confusion_pairs():
    from colorsight.benchmarks.separation import CONFUSION_PAIRS, pair_separation

    for kind, colors in CONFUSION_PAIRS.items():
        report = pair_separation(Profile(kind, 100, 100), *colors)
        assert report["simulated_rgb_distance"] < report["original_rgb_distance"]
        assert report["recolored_then_simulated_rgb_distance"] > report["simulated_rgb_distance"]


def test_neutral_gray_stays_near_gray():
    gray = np.full((2, 2, 3), 128, dtype=np.uint8)
    for kind in ("protan", "deutan", "tritan"):
        simulated = process_frame(gray, Profile(kind, 100, 100), "simulate").image
        corrected = process_frame(gray, Profile(kind, 100, 100), "correct").image
        assert np.max(np.abs(simulated.astype(np.int16) - 128)) <= 1
        assert np.max(np.abs(corrected.astype(np.int16) - 128)) <= 1


def test_empty_and_wrong_shape_frames_are_rejected():
    profile = Profile("deutan", 100, 50)
    with pytest.raises(ValueError):
        process_frame(np.zeros((0, 4, 3), dtype=np.uint8), profile, "simulate")
    with pytest.raises(ValueError):
        process_frame(np.zeros((4, 4), dtype=np.uint8), profile, "simulate")


def _luminance(rgb: np.ndarray) -> float:
    linear = srgb_uint8_to_linear(rgb)
    # sRGB / IEC 61966-2-1 relative luminance coefficients.
    y = 0.2126729 * linear[..., 0] + 0.7151522 * linear[..., 1] + 0.0721750 * linear[..., 2]
    return float(np.mean(y))
