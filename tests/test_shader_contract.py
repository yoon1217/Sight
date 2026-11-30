import json
from pathlib import Path

import numpy as np

from colorsight.app import main
from colorsight.benchmarks.timing import synthetic_frame
from colorsight.core.matrices import shift_matrix, simulation_matrix
from colorsight.core.pipeline import process_frame
from colorsight.core.shader_contract import shade_like_gpu, shader_uniforms
from colorsight.profiles.profile import Profile


def test_uniforms_match_the_published_matrices():
    profile = Profile("deutan", 80, 40)
    payload = shader_uniforms(profile, "correct")
    expected = simulation_matrix("deutan", 0.8).astype(np.float32).reshape(-1)
    assert np.allclose(np.asarray(payload["sim"], dtype=np.float32), expected, atol=1e-6, rtol=0.0)
    assert np.allclose(
        np.asarray(payload["shift"], dtype=np.float32).reshape(3, 3),
        shift_matrix("deutan").astype(np.float32),
        atol=1e-6,
        rtol=0.0,
    )
    assert payload["strength"] == np.float32(0.4)
    assert payload["mode"] == 2
    assert len(payload["sim"]) == 9


def test_compare_mode_is_not_a_shader_uniform():
    try:
        shader_uniforms(Profile("protan", 100, 100), "compare")
    except ValueError as exc:
        assert "compare" in str(exc)
    else:
        raise AssertionError("compare should not export as a shader mode")


def test_gpu_formula_stays_within_one_code_of_the_cpu_path():
    frame = synthetic_frame(48, 32)
    profile = Profile("tritan", 55, 70)
    for mode in ("simulate", "correct", "original"):
        cpu = process_frame(frame, profile, mode).image
        gpu = shade_like_gpu(frame, profile, mode)
        delta = np.max(np.abs(cpu.astype(np.int16) - gpu.astype(np.int16)))
        assert delta <= 1


def test_shader_and_script_share_uniform_names_and_do_not_call_quest():
    root = Path(__file__).resolve().parents[1]
    shader = (root / "unity/Assets/Shaders/ColorSightCamera.shader").read_text(encoding="utf-8")
    script = (root / "unity/Assets/Scripts/ColorSightMaterialSetup.cs").read_text(encoding="utf-8")
    hlsl = (root / "unity/Assets/Shaders/ColorSightTransform.hlsl").read_text(encoding="utf-8")
    for name in ("_MainTex", "_SimRow0", "_ShiftRow2", "_Strength", "_Mode", "ColorSightSimulate"):
        assert name in shader
    assert "ColorSightSimulate" in hlsl
    assert "PassthroughCameraAccess" not in shader
    assert "PassthroughCameraAccess" not in script
    assert "SetTexture(\"_MainTex\"" in script
    assert "NOT COMPILED IN UNITY" in shader


def test_cli_writes_shader_uniforms(tmp_path):
    target = tmp_path / "uniforms.json"
    assert main(["shader-uniforms", "--type", "protan", "--severity", "100", "--strength", "25", "--output", str(target)]) == 0
    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["mode"] == 2
    assert abs(payload["sim"][0] - 0.152286) < 1e-6
