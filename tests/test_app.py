import os
from pathlib import Path
import subprocess
import sys

import numpy as np

from colorsight.app import main
from colorsight.benchmarks.timing import measure_repeats, synthetic_frame
from colorsight.core.pipeline import process_frame
from colorsight.profiles.profile import Profile


def test_benchmark_timer_reports_non_negative_samples():
    profile = Profile("deutan", 100, 80)
    frame = synthetic_frame(160, 90)

    def once():
        return process_frame(frame, profile, "correct")

    report = measure_repeats(once, repeats=4, warmup=1)
    assert report["median_ms"] >= 0.0
    assert report["fps_from_median"] > 0.0
    assert report["repeats"] == 4


def test_cli_image_compare_and_missing_file(tmp_path):
    source = tmp_path / "in.png"
    destination = tmp_path / "out.png"
    image = np.zeros((20, 30, 3), dtype=np.uint8)
    image[:, :10] = (220, 30, 30)
    image[:, 10:20] = (30, 160, 40)
    image[:, 20:] = (30, 60, 200)
    from colorsight.input.image_source import write_rgb_image, read_rgb_image

    write_rgb_image(source, image)
    assert main(["image", "--input", str(source), "--output", str(destination), "--type", "deutan", "--mode", "compare"]) == 0
    saved = read_rgb_image(destination)
    assert saved.shape[1] > image.shape[1]
    assert main(["image", "--input", str(tmp_path / "missing.png"), "--output", str(destination)]) == 2


def test_cli_profile_save(tmp_path):
    path = tmp_path / "saved.json"
    assert main(["profile-save", "--output", str(path), "--type", "tritan", "--severity", "25", "--strength", "40", "--name", "demo"]) == 0
    loaded = Profile.load(path)
    assert loaded.cvd_type == "tritan"
    assert loaded.severity_percent == 25
    assert loaded.strength_percent == 40


def test_video_writes_every_frame_on_cpu_and_gpu(tmp_path, capsys):
    import json

    from colorsight.input.video_source import VideoSource
    from colorsight.output.video_writer import VideoSink

    source_path = tmp_path / "in.avi"
    with VideoSink(source_path, 30, (32, 24)) as sink:
        for index in range(4):
            frame = np.zeros((24, 32, 3), dtype=np.uint8)
            frame[:, :] = (40 + index * 40, 20, 180)
            sink.write_rgb(frame)
        saved_source = sink.path

    for flag in (["--cpu"], []):
        destination = tmp_path / ("cpu.avi" if flag else "gpu.avi")
        code = main(["video", "--input", str(saved_source), "--output", str(destination), "--type", "deutan", "--severity", "100", "--strength", "80", *flag])
        assert code == 0
        payload = json.loads(capsys.readouterr().out)
        assert payload["frames"] == 4
        assert payload["frames_written"] == 4
        assert payload["frames_dropped"] == 0
        assert payload["device"] == ("cpu" if flag else "gpu")
        with VideoSource(payload["output"]) as video:
            count = 0
            while video.read() is not None:
                count += 1
        assert count == 4


def test_public_imports_do_not_cycle():
    env = os.environ.copy()
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
    script = "from colorsight.profiles import Profile; from colorsight.core import process_frame; from colorsight.app import main"
    completed = subprocess.run([sys.executable, "-c", script], env=env, check=False, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr


def test_hlsl_kernel_keeps_the_published_protan_coefficient():
    hlsl = Path("unity/Assets/Shaders/ColorSightTransform.hlsl").read_text(encoding="utf-8")
    assert "0.152286" in hlsl
    assert "0.7" in hlsl
    assert "NOT COMPILED" in hlsl
