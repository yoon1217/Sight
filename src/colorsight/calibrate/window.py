"""Keyboard loop for the display match. The session decides what each key means."""

from __future__ import annotations

import json
import sys

import cv2

from colorsight.calibrate.screen import render_match_frame
from colorsight.calibrate.session import MatchSession
from colorsight.input.errors import ColorSightError

_INTRO = """\
두 색이 같게 보이면 S, 다르게 보이면 D 입니다.
맞추는 동안에는 퍼센트를 보여 주지 않습니다.
가끔 확인 문항이 들어갑니다. 정말 같은 색과, 밝기가 분명히 다른 색입니다.
끝나면 1% 단위로 다시 맞추고, 보정 강도를 고릅니다.
이것은 색각 검사가 아닙니다. 이 모니터에서 Machado 모델의 심각도를 맞추는 절차이며, 진단이 아닙니다.
q 는 저장하지 않고 끝냅니다.
"""


def run_match_window(types: tuple[str, ...], output: str, name: str, strength_percent: float) -> int:
    session = MatchSession(types, strength_percent)
    print(_INTRO, file=sys.stderr)
    window = "ColorSight match"
    try:
        cv2.namedWindow(window, cv2.WINDOW_NORMAL)
    except cv2.error as exc:
        raise ColorSightError("맞추기 창을 열 수 없습니다.") from exc
    try:
        while session.phase not in ("done", "rejected"):
            trial = session.current()
            frame = render_match_frame(trial.left, trial.right, trial.lines, swap=trial.swap)
            cv2.imshow(window, cv2.cvtColor(frame, cv2.COLOR_RGB2BGR))
            key = cv2.waitKey(0) & 0xFF
            if key in (ord("q"), 27):
                print("저장하지 않고 종료합니다.", file=sys.stderr)
                return 0
            _apply_key(session, key)
        if session.phase == "rejected":
            print("확인 문항이 맞지 않아 프로필을 저장하지 않습니다. 다시 실행해 주세요.", file=sys.stderr)
            return 2
        profile = session.profile(name)
        profile.save(output)
        print(json.dumps(profile.to_dict(), ensure_ascii=False, indent=2))
        print(f"저장: {output}", file=sys.stderr)
        print(
            "웹캠에 쓰려면: .\\.venv\\Scripts\\python.exe -m colorsight webcam --profile "
            + output,
            file=sys.stderr,
        )
        return 0
    finally:
        cv2.destroyAllWindows()


def _apply_key(session: MatchSession, key: int) -> None:
    if session.phase == "staircase":
        if key in (ord("s"), ord("S")):
            session.submit(True)
        elif key in (ord("d"), ord("D")):
            session.submit(False)
        return
    if session.phase == "choose":
        for index, kind in enumerate(session.types, start=1):
            if key == ord(str(index)):
                session.choose(kind)
                return
        if key in (13, 10):
            session.accept()
        return
    if session.phase == "fine":
        if key in (ord("-"), ord("_")):
            session.nudge_severity(-1)
        elif key in (ord("="), ord("+")):
            session.nudge_severity(1)
        elif key in (13, 10):
            session.accept()
        return
    if session.phase == "strength":
        if key == ord("["):
            session.nudge_strength(-5)
        elif key == ord("]"):
            session.nudge_strength(5)
        elif key in (13, 10):
            session.accept()
