"""Staircase that fits a Machado severity without showing the number first.

A "same" answer means the person confuses a pair that the model collapses at
the current severity, so the next pair is a stronger severity. A "different"
answer moves to a milder pair. The percent is hidden until the fine step.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from colorsight.calibrate.probes import probe
from colorsight.core.pipeline import process_frame
from colorsight.profiles.profile import Profile

CATCH_SAME = ((128, 128, 128), (128, 128, 128))
CATCH_DIFFERENT = ((32, 32, 32), (220, 220, 220))


@dataclass(frozen=True)
class Trial:
    phase: str
    kind: str
    cvd_type: str
    severity_percent: int | None
    left: tuple[int, int, int]
    right: tuple[int, int, int]
    swap: bool
    lines: list[str]


class SeverityStaircase:
    """Adaptive severity on a 1-percent grid. Six reversals, or a firm floor or ceiling."""

    def __init__(self) -> None:
        self.severity = 50
        self.step = 20
        self.reversals: list[int] = []
        self.trials = 0
        self._last: bool | None = None
        self._low_different = 0
        self._high_same = 0

    def note(self, same: bool, shown: int) -> None:
        self.trials += 1
        if self._last is not None and same != self._last:
            self.reversals.append(int(shown))
            self.step = max(5, self.step // 2)
        self._last = same
        if same and shown >= 100:
            self._high_same += 1
            self.severity = 100
            return
        self._high_same = 0
        if same:
            self.severity = min(100, int(shown) + self.step)
            return
        self.severity = max(0, int(shown) - self.step)
        if self.severity == 0:
            self._low_different += 1

    def finished(self) -> bool:
        return len(self.reversals) >= 6 or self.trials >= 24 or self._low_different >= 1 or self._high_same >= 2

    def estimate(self) -> float:
        if self.reversals:
            return float(np.median(self.reversals[-4:]))
        if self._high_same >= 2:
            return 100.0
        if self._low_different:
            return 0.0
        return float(self.severity)


class MatchSession:
    """Three phases: hidden staircase, 1% fine match, then correction strength."""

    def __init__(self, types: tuple[str, ...], strength_percent: float = 80.0) -> None:
        if not types:
            raise ValueError("맞출 색각 유형이 없습니다.")
        self.types = tuple(types)
        self.strength_percent = float(strength_percent)
        self.estimates: dict[str, float] = {}
        self.selected = self.types[0]
        self.fine_severity = 50
        self.failed_catches = 0
        self.phase = "staircase"
        self._type_index = 0
        self._stairs = {kind: SeverityStaircase() for kind in self.types}
        self._since_catch = 0
        self._catch_index = 0
        self._serial = 0
        self._open: Trial | None = None

    def current(self) -> Trial:
        if self._open is None:
            self._open = self._make()
        return self._open

    def submit(self, same: bool) -> None:
        trial = self.current()
        self._open = None
        if trial.kind == "probe":
            self._stairs[trial.cvd_type].note(same, int(trial.severity_percent or 0))
            self._since_catch += 1
            self._close_finished_type()
            return
        if trial.kind.startswith("catch"):
            expected_same = trial.kind == "catch-same"
            if same != expected_same:
                self.failed_catches += 1
                if self.failed_catches >= 2:
                    self.phase = "rejected"
            return
        raise ValueError("이 화면은 같다/다르다 답이 아닙니다.")

    def nudge_severity(self, delta: int) -> None:
        if self.phase != "fine":
            return
        self.fine_severity = int(np.clip(self.fine_severity + delta, 0, 100))
        self._open = None

    def nudge_strength(self, delta: int) -> None:
        if self.phase != "strength":
            return
        self.strength_percent = float(np.clip(self.strength_percent + delta, 0.0, 100.0))
        self._open = None

    def choose(self, cvd_type: str) -> None:
        if self.phase != "choose" or cvd_type not in self.estimates:
            return
        self.selected = cvd_type
        self.fine_severity = int(round(self.estimates[cvd_type]))
        self._open = None

    def accept(self) -> None:
        self._open = None
        if self.phase == "choose":
            self.phase = "fine"
        elif self.phase == "fine":
            self.phase = "strength"
        elif self.phase == "strength":
            self.phase = "done"

    def profile(self, name: str) -> Profile:
        if self.phase != "done":
            raise ValueError("맞추기가 끝나기 전에는 프로필을 만들지 않습니다.")
        listed = ", ".join(f"{kind} {value:.0f}" for kind, value in self.estimates.items())
        return Profile(
            cvd_type=self.selected,
            severity_percent=float(self.fine_severity),
            strength_percent=self.strength_percent,
            name=name,
            notes=f"이 모니터에서 혼동축 색쌍을 맞춘 값입니다. 색각 검사가 아니며 진단이 아닙니다. {listed}",
        )

    def _close_finished_type(self) -> None:
        kind = self.types[self._type_index]
        stair = self._stairs[kind]
        if not stair.finished():
            return
        self.estimates[kind] = stair.estimate()
        self._type_index += 1
        self._since_catch = 0
        if self._type_index < len(self.types):
            return
        self.selected = max(self.estimates, key=self.estimates.get)
        self.fine_severity = int(round(self.estimates[self.selected]))
        self.phase = "choose" if len(self.types) > 1 else "fine"

    def _make(self) -> Trial:
        if self.phase == "rejected":
            raise ValueError("확인 문항이 맞지 않아 이 맞추기는 저장하지 않습니다.")
        if self.phase == "staircase":
            if self._since_catch >= 4:
                self._since_catch = 0
                return self._catch()
            return self._probe_trial()
        if self.phase == "choose":
            return self._choose_trial()
        if self.phase == "fine":
            return self._pair_trial("fine", self.selected, self.fine_severity, self._fine_lines())
        if self.phase == "strength":
            return self._strength_trial()
        raise ValueError("맞추기가 이미 끝났습니다.")

    def _probe_trial(self) -> Trial:
        kind = self.types[self._type_index]
        shown = int(np.clip(self._stairs[kind].severity, 1, 100))
        # The percent stays off the ASCII lines until the fine step.
        return self._pair_trial("probe", kind, shown, [kind, "S same", "D different", "Q quit", "not a diagnosis"])

    def _catch(self) -> Trial:
        same = self._catch_index % 2 == 0
        self._catch_index += 1
        left, right = CATCH_SAME if same else CATCH_DIFFERENT
        kind = self.types[self._type_index]
        return Trial(
            phase="staircase",
            kind="catch-same" if same else "catch-different",
            cvd_type=kind,
            severity_percent=None,
            left=left,
            right=right,
            swap=self._next_swap(),
            lines=[kind, "S same", "D different", "Q quit", "not a diagnosis"],
        )

    def _choose_trial(self) -> Trial:
        shown = max(1, int(self.fine_severity))
        lines = ["pick the closest axis"]
        for index, kind in enumerate(self.types, start=1):
            lines.append(f"{index} {kind} {self.estimates[kind]:.0f}")
        ordered = sorted(self.estimates, key=self.estimates.get, reverse=True)
        if len(ordered) > 1 and self.estimates[ordered[0]] - self.estimates[ordered[1]] <= 10:
            lines.append("top axes are close, compare them")
        lines.extend(["Enter accepts the highlighted axis", "not a diagnosis"])
        return self._pair_trial("choose", self.selected, shown, lines)

    def _fine_lines(self) -> list[str]:
        return [
            f"{self.selected} severity {self.fine_severity}",
            "looks different: -",
            "looks same: =",
            "Enter accepts",
            "not a diagnosis",
        ]

    def _strength_trial(self) -> Trial:
        shown = max(1, int(self.fine_severity))
        pair = probe(self.selected, shown)
        image = np.array([[pair.left, pair.right]], dtype=np.uint8)
        profile = Profile(self.selected, shown, self.strength_percent)
        recolored = process_frame(image, profile, "correct").image
        left = _triple(recolored[0, 0])
        right = _triple(recolored[0, 1])
        return Trial(
            phase="strength",
            kind="strength",
            cvd_type=self.selected,
            severity_percent=shown,
            left=left,
            right=right,
            swap=False,
            lines=[
                f"strength {self.strength_percent:.0f}",
                "less: [",
                "more: ]",
                "Enter saves",
                "not a diagnosis",
            ],
        )

    def _pair_trial(self, kind: str, cvd_type: str, severity_percent: int, lines: list[str]) -> Trial:
        pair = probe(cvd_type, max(1, severity_percent))
        return Trial(
            phase=self.phase,
            kind=kind,
            cvd_type=cvd_type,
            severity_percent=int(severity_percent),
            left=pair.left,
            right=pair.right,
            swap=self._next_swap(),
            lines=lines,
        )

    def _next_swap(self) -> bool:
        self._serial += 1
        return self._serial % 2 == 0


def _triple(color: np.ndarray) -> tuple[int, int, int]:
    return int(color[0]), int(color[1]), int(color[2])
