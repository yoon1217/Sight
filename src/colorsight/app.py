"""Command line for the PC MVP. Quest is not invoked from here."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

from colorsight import __version__
from colorsight.benchmarks.separation import CONFUSION_PAIRS, pair_separation
from colorsight.benchmarks.timing import measure_repeats, synthetic_frame
from colorsight.core.matrices import CVD_TYPES, normalize_cvd_type
from colorsight.core.pipeline import process_frame
from colorsight.core.shader_contract import shader_uniforms
from colorsight.input.errors import ColorSightError, InputError, WebcamUnavailableError
from colorsight.input.image_source import read_rgb_image, write_rgb_image
from colorsight.input.video_source import VideoSource
from colorsight.input.webcam_source import WebcamSource
from colorsight.output.chart import make_color_chart
from colorsight.output.compose import compose_comparison, draw_hud
from colorsight.output.video_writer import VideoSink
from colorsight.profiles.profile import Profile, ProfileError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="colorsight",
        description="ColorSight XR PC MVP. 색각 시뮬레이션과 Daltonization 보정. 의학적 효과를 검증하지 않습니다.",
    )
    parser.add_argument("--version", action="version", version=f"colorsight {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    image = sub.add_parser("image", help="이미지 한 장을 처리하고 저장합니다.")
    _add_profile_args(image)
    image.add_argument("--input", required=True, help="입력 이미지 경로")
    image.add_argument("--output", required=True, help="출력 이미지 경로")
    image.add_argument("--mode", default="correct", help="original, simulate, correct, compare")
    image.add_argument("--gpu", action="store_true", help="이 PC의 OpenGL로 처리합니다. Quest GPU가 아닙니다.")
    image.set_defaults(func=command_image)

    video = sub.add_parser("video", help="로컬 동영상을 처리하고 저장합니다.")
    _add_profile_args(video)
    video.add_argument("--input", required=True)
    video.add_argument("--output", required=True)
    video.add_argument("--mode", default="correct")
    video.add_argument("--cpu", action="store_true", help="GPU 대신 CPU로 모든 프레임을 처리합니다.")
    video.set_defaults(func=command_video)

    webcam = sub.add_parser("webcam", help="웹캠 미리보기를 엽니다. 카메라가 없으면 종료합니다.")
    _add_profile_args(webcam)
    webcam.add_argument("--camera", type=int, default=0, help="카메라 번호. 기본값 0")
    webcam.add_argument("--mode", default="correct")
    webcam.add_argument("--snapshot-dir", default="output", help="s 키로 저장할 폴더")
    webcam.add_argument("--cpu", action="store_true", help="GPU 대신 CPU로 받은 프레임을 모두 처리합니다.")
    webcam.set_defaults(func=command_webcam)

    benchmark = sub.add_parser("benchmark", help="색 변환만의 처리 시간을 측정합니다.")
    _add_profile_args(benchmark)
    benchmark.add_argument("--width", type=int, default=1280)
    benchmark.add_argument("--height", type=int, default=720)
    benchmark.add_argument("--repeats", type=int, default=30)
    benchmark.add_argument("--mode", default="correct")
    benchmark.set_defaults(func=command_benchmark)

    save = sub.add_parser("profile-save", help="JSON 프로필을 저장합니다.")
    _add_profile_args(save)
    save.add_argument("--output", required=True)
    save.add_argument("--name", default="untitled")
    save.add_argument("--notes", default="")
    save.set_defaults(func=command_profile_save)

    chart = sub.add_parser("make-chart", help="샘플 색상표를 만듭니다.")
    chart.add_argument("--output", default="samples/color_chart.png")
    chart.set_defaults(func=command_make_chart)

    calibrate = sub.add_parser(
        "calibrate",
        help="이 모니터에서 혼동축 색쌍으로 유형과 정도를 맞춥니다. 색각 검사가 아닙니다.",
    )
    calibrate.add_argument("--type", dest="cvd_type", help="protan, deutan, tritan. 없으면 세 축을 모두 맞춥니다.")
    calibrate.add_argument("--output", default="output/self_match.json")
    calibrate.add_argument("--name", default="self-match")
    calibrate.add_argument("--strength", type=float, help="보정 강도의 시작값 0~100. 창에서 다시 조절합니다.")
    calibrate.set_defaults(func=command_calibrate)

    uniforms = sub.add_parser("shader-uniforms", help="셰이더에 넘길 행렬 JSON을 만듭니다. Quest에서 실행하지 않습니다.")
    _add_profile_args(uniforms)
    uniforms.add_argument("--mode", default="correct")
    uniforms.add_argument("--output", help="저장할 JSON 경로. 없으면 화면에만 출력합니다.")
    uniforms.set_defaults(func=command_shader_uniforms)
    return parser


def _add_profile_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--profile", help="JSON 프로필 경로")
    parser.add_argument("--type", dest="cvd_type", help="protan, deutan, tritan")
    parser.add_argument("--severity", type=float, help="시뮬레이션 강도 0~100. 100은 공개 행렬의 이색형 단계")
    parser.add_argument("--strength", type=float, help="보정 강도 0~100")


def resolve_profile(args: argparse.Namespace) -> Profile:
    if args.profile:
        profile = Profile.load(args.profile)
    else:
        profile = Profile(
            cvd_type=args.cvd_type or "deutan",
            severity_percent=100 if args.severity is None else args.severity,
            strength_percent=100 if args.strength is None else args.strength,
            name="cli",
        )
    changes = {}
    if args.cvd_type:
        changes["cvd_type"] = args.cvd_type
    if args.severity is not None:
        changes["severity_percent"] = args.severity
    if args.strength is not None:
        changes["strength_percent"] = args.strength
    if changes:
        profile = profile.adjusted(**changes)
    return profile


def render(rgb: np.ndarray, profile: Profile, mode: str, measure_clip: bool = False):
    result = process_frame(rgb, profile, mode, measure_clip=measure_clip)
    if result.mode == "compare":
        if result.simulated is None or result.corrected is None:
            raise InputError("비교 영상을 만들지 못했습니다.")
        return compose_comparison(rgb, result.simulated, result.corrected), result
    if result.image is None:
        raise InputError("처리된 프레임이 없습니다.")
    return result.image, result


def command_image(args: argparse.Namespace) -> int:
    profile = resolve_profile(args)
    rgb = read_rgb_image(args.input)
    if args.gpu:
        from colorsight.gpu.recolor import recolor_image

        image, process_ms, renderer = recolor_image(rgb, profile, args.mode)
        write_rgb_image(args.output, image)
        print(json.dumps({
            "input": args.input,
            "output": args.output,
            "mode": args.mode,
            "cvd_type": profile.cvd_type,
            "severity_percent": profile.severity_percent,
            "strength_percent": profile.strength_percent,
            "process_ms": process_ms,
            "gpu": renderer,
            "gpu_note": "Desktop OpenGL on this PC. Not a Quest measurement.",
        }, ensure_ascii=False, indent=2))
        return 0
    image, result = render(rgb, profile, args.mode, measure_clip=True)
    write_rgb_image(args.output, image)
    _print_result(profile, result, extra={"input": args.input, "output": args.output, "mode": result.mode})
    return 0


def command_video(args: argparse.Namespace) -> int:
    profile = resolve_profile(args)
    processor, device = _open_processor(force_cpu=args.cpu)
    source = VideoSource(args.input)
    source_fps = source.fps
    sink: VideoSink | None = None
    samples: list[float] = []
    loops: list[float] = []
    frames = 0
    started = time.perf_counter()
    try:
        frame = source.read()
        if frame is None:
            raise InputError(f"동영상에 읽을 프레임이 없습니다: {args.input}")
        while frame is not None:
            tick = time.perf_counter()
            view, process_ms = transform_frame(frame, profile, args.mode, processor)
            if sink is None:
                sink = VideoSink(args.output, source_fps or 30.0, (view.shape[1], view.shape[0]))
            sink.write_rgb(view)
            loops.append((time.perf_counter() - tick) * 1000.0)
            samples.append(process_ms)
            frames += 1
            if frames % 60 == 0:
                print(f"frames={frames} last_process_ms={process_ms:.2f}", file=sys.stderr)
            frame = source.read()
    finally:
        source.release()
        if sink is not None:
            sink.release()
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    process = np.asarray(samples, dtype=np.float64)
    loop = np.asarray(loops, dtype=np.float64)
    median = float(np.median(process)) if frames else 0.0
    median_loop = float(np.median(loop)) if frames else 0.0
    budget_ms = 1000.0 / source_fps if source_fps > 0 else 1000.0 / 30.0
    summary = {
        "input": args.input,
        "output": str(sink.path) if sink is not None else args.output,
        "codec": sink.codec if sink is not None else "",
        "fell_back": bool(sink.fell_back) if sink is not None else False,
        "device": device,
        "frames": frames,
        "frames_written": frames,
        "frames_dropped": 0,
        "source_fps": source_fps,
        "budget_ms": budget_ms,
        "mean_process_ms": float(process.mean()) if frames else 0.0,
        "median_process_ms": median,
        "median_loop_ms": median_loop,
        "transform_fps_from_median": (1000.0 / median) if median > 0 else 0.0,
        "keeps_realtime": bool(frames) and median_loop < budget_ms,
        "elapsed_ms": elapsed_ms,
        "mode": args.mode,
        "cvd_type": profile.cvd_type,
        "severity_percent": profile.severity_percent,
        "strength_percent": profile.strength_percent,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def command_webcam(args: argparse.Namespace) -> int:
    profile = resolve_profile(args)
    mode = args.mode
    processor, device = _open_processor(force_cpu=args.cpu)
    source = WebcamSource(args.camera)
    window = "ColorSight XR"
    try:
        cv2.namedWindow(window, cv2.WINDOW_NORMAL)
        fps_ema: float | None = None
        shown_loop = 0.0
        print(f"웹캠 미리보기 ({device}). 받은 프레임은 건너뛰지 않습니다. q 종료", file=sys.stderr)
        while True:
            loop_started = time.perf_counter()
            frame = source.read()
            if frame is None:
                raise InputError("웹캠 프레임을 읽지 못했습니다. 다른 프로그램이 카메라를 사용 중인지 확인하세요.")
            image, process_ms = transform_frame(frame, profile, mode, processor)
            bgr = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
            draw_hud(
                bgr,
                [
                    f"{device} {profile.cvd_type} sev {profile.severity_percent:.0f}% str {profile.strength_percent:.0f}% {mode}",
                    f"process {process_ms:.1f} ms  loop {shown_loop:.1f} ms  {0.0 if fps_ema is None else fps_ema:.1f} fps",
                    "assistive recolor, not a medical device",
                    "q quit  1 protan  2 deutan  3 tritan  [ ] strength  s save",
                ],
                inplace=True,
            )
            cv2.imshow(window, bgr)
            key = cv2.waitKey(1) & 0xFF
            shown_loop = (time.perf_counter() - loop_started) * 1000.0
            instant = 1000.0 / shown_loop if shown_loop > 0 else 0.0
            fps_ema = instant if fps_ema is None else (0.9 * fps_ema + 0.1 * instant)
            if key in (ord("q"), 27):
                break
            if key == ord("1"):
                profile = profile.adjusted(cvd_type="protan")
            elif key == ord("2"):
                profile = profile.adjusted(cvd_type="deutan")
            elif key == ord("3"):
                profile = profile.adjusted(cvd_type="tritan")
            elif key == ord("["):
                profile = profile.adjusted(strength_percent=max(0.0, profile.strength_percent - 5.0))
            elif key == ord("]"):
                profile = profile.adjusted(strength_percent=min(100.0, profile.strength_percent + 5.0))
            elif key in (ord("-"), ord("_")):
                profile = profile.adjusted(severity_percent=max(0.0, profile.severity_percent - 5.0))
            elif key in (ord("="), ord("+")):
                profile = profile.adjusted(severity_percent=min(100.0, profile.severity_percent + 5.0))
            elif key == ord("o"):
                mode = "original"
            elif key == ord("m"):
                mode = "simulate"
            elif key == ord("c"):
                mode = "correct"
            elif key == ord("v"):
                mode = "compare"
            elif key == ord("s"):
                target = Path(args.snapshot_dir) / "webcam_snapshot.png"
                write_rgb_image(target, image)
                print(f"snapshot={target}", file=sys.stderr)
    finally:
        source.release()
        cv2.destroyAllWindows()
    return 0


def _open_processor(force_cpu: bool):
    """Return a GPU recolorer, or None when the CPU path should keep every frame."""
    if force_cpu:
        return None, "cpu"
    from colorsight.gpu.recolor import GpuUnavailableError, get_gpu

    try:
        gpu = get_gpu()
    except GpuUnavailableError as exc:
        print(f"GPU를 열 수 없어 CPU로 모든 프레임을 처리합니다: {exc}", file=sys.stderr)
        return None, "cpu"
    return gpu, "gpu"


def transform_frame(frame: np.ndarray, profile: Profile, mode: str, processor) -> tuple[np.ndarray, float]:
    """Recolor one frame. The caller writes or shows every returned frame."""
    if processor is None:
        view, result = render(frame, profile, mode, measure_clip=False)
        return view, result.process_ms
    if mode == "compare":
        started = time.perf_counter()
        simulated, _ = processor.recolor(frame, profile, "simulate")
        corrected, _ = processor.recolor(frame, profile, "correct")
        return compose_comparison(frame, simulated, corrected), (time.perf_counter() - started) * 1000.0
    return processor.recolor(frame, profile, mode)


def command_benchmark(args: argparse.Namespace) -> int:
    profile = resolve_profile(args)
    frame = synthetic_frame(args.width, args.height)

    def once() -> None:
        process_frame(frame, profile, args.mode, measure_clip=False)

    timing = measure_repeats(once, repeats=args.repeats, warmup=3)
    sample = process_frame(frame, profile, args.mode, measure_clip=True)
    separations = {
        kind: pair_separation(Profile(kind, profile.severity_percent, profile.strength_percent), *colors)
        for kind, colors in CONFUSION_PAIRS.items()
    }
    report = {
        "hardware_note": "CPU timing on this PC. No Quest and no webcam are included.",
        "width": args.width,
        "height": args.height,
        "mode": args.mode,
        "cvd_type": profile.cvd_type,
        "severity_percent": profile.severity_percent,
        "strength_percent": profile.strength_percent,
        "clip_fraction": sample.clip_fraction,
        "timing": timing,
        "model_separation": separations,
        "model_separation_note": (
            "Each pair is a diagnostic example that this severity-1 model collapses. "
            "Distances are inside the model, not a user study. "
            "timing excludes the out-of-gamut count; clip_fraction is one extra frame."
        ),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def command_profile_save(args: argparse.Namespace) -> int:
    profile = resolve_profile(args)
    profile = profile.adjusted(name=args.name, notes=args.notes)
    profile.save(args.output)
    print(json.dumps({"saved": args.output, **profile.to_dict()}, ensure_ascii=False, indent=2))
    return 0


def command_calibrate(args: argparse.Namespace) -> int:
    from colorsight.calibrate.window import run_match_window

    types = (normalize_cvd_type(args.cvd_type),) if args.cvd_type else CVD_TYPES
    strength = 80.0 if args.strength is None else float(args.strength)
    return run_match_window(types, args.output, args.name, strength)


def command_shader_uniforms(args: argparse.Namespace) -> int:
    profile = resolve_profile(args)
    payload = shader_uniforms(profile, args.mode)
    text = json.dumps(payload, indent=2)
    if args.output:
        target = Path(args.output)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


def command_make_chart(args: argparse.Namespace) -> int:
    write_rgb_image(args.output, make_color_chart())
    print(json.dumps({"output": args.output}, ensure_ascii=False))
    return 0


def _print_result(profile: Profile, result, extra: dict) -> None:
    payload = {
        **extra,
        "cvd_type": profile.cvd_type,
        "severity_percent": profile.severity_percent,
        "strength_percent": profile.strength_percent,
        "process_ms": result.process_ms,
        "clip_fraction": result.clip_fraction,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    if result.clip_fraction > 0.05:
        print(
            "알림: 결과 픽셀의 5% 이상이 표시 범위를 벗어나 잘렸습니다. 보정 강도를 낮추면 줄어들 수 있습니다.",
            file=sys.stderr,
        )


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except WebcamUnavailableError as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 3
    except (ColorSightError, ProfileError, ValueError) as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("중단되었습니다.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
