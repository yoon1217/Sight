import numpy as np

from colorsight.app import build_parser
from colorsight.calibrate.probes import confusion_axis, probe
from colorsight.calibrate.screen import render_match_frame
from colorsight.calibrate.session import MatchSession
from colorsight.core.matrices import CVD_TYPES


def _drive(session: MatchSession, truth) -> None:
    steps = 0
    while session.phase == "staircase" and steps < 200:
        trial = session.current()
        if trial.kind == "catch-same":
            session.submit(True)
        elif trial.kind == "catch-different":
            session.submit(False)
        else:
            assert trial.kind == "probe"
            session.submit(int(trial.severity_percent) <= truth(trial.cvd_type))
        steps += 1
    assert steps < 200


def test_harder_severity_uses_a_wider_pair():
    for kind in CVD_TYPES:
        mild = probe(kind, 20)
        strong = probe(kind, 80)
        assert strong.original_distance > mild.original_distance
        assert strong.simulated_distance <= 22.0
        assert mild.left != mild.right


def test_confusion_axis_has_no_luma():
    luma = np.array([0.2126, 0.7152, 0.0722])
    axis = confusion_axis("deutan")
    assert abs(float(np.linalg.norm(axis)) - 1.0) < 1e-6
    assert abs(float(np.dot(axis, luma))) < 1e-6


def test_scripted_observer_lands_near_the_hidden_severity():
    session = MatchSession(("deutan",))
    _drive(session, lambda _kind: 40)
    assert session.phase == "fine"
    assert abs(session.fine_severity - 40) <= 15
    session.accept()
    session.accept()
    profile = session.profile("demo")
    assert profile.cvd_type == "deutan"
    assert "진단이 아닙니다" in profile.notes


def test_three_axes_select_the_strongest_match():
    truths = {"protan": 15, "deutan": 70, "tritan": 10}
    session = MatchSession(("protan", "deutan", "tritan"))
    _drive(session, lambda kind: truths[kind])
    assert session.phase == "choose"
    assert session.selected == "deutan"
    assert abs(session.estimates["deutan"] - 70) <= 15
    assert any(line.startswith("2 deutan") for line in session.current().lines)


def test_staircase_lines_hide_the_percent():
    session = MatchSession(("protan",))
    trial = session.current()
    assert trial.kind == "probe"
    assert "severity" not in " ".join(trial.lines)
    assert trial.severity_percent == 50


def test_two_missed_checks_reject_the_match():
    session = MatchSession(("deutan",))
    for _ in range(4):
        assert session.current().kind == "probe"
        session.submit(True)
    assert session.current().kind == "catch-same"
    session.submit(False)
    assert session.failed_catches == 1
    session.submit(False)
    for _ in range(3):
        assert session.current().kind == "probe"
        session.submit(False)
    assert session.current().kind == "catch-different"
    session.submit(True)
    assert session.phase == "rejected"


def test_match_frame_paints_the_two_patches():
    frame = render_match_frame((10, 20, 30), (200, 210, 220), ["S same"], swap=False)
    assert tuple(int(v) for v in frame[80, 230]) == (10, 20, 30)
    assert tuple(int(v) for v in frame[80, 700]) == (200, 210, 220)
    swapped = render_match_frame((10, 20, 30), (200, 210, 220), ["S same"], swap=True)
    assert tuple(int(v) for v in swapped[80, 230]) == (200, 210, 220)


def test_floor_and_ceiling_answers():
    floor = MatchSession(("tritan",))
    _drive(floor, lambda _kind: -1)
    assert floor.phase == "fine"
    assert floor.fine_severity == 0

    ceiling = MatchSession(("tritan",))
    _drive(ceiling, lambda _kind: 100)
    assert ceiling.phase == "fine"
    assert ceiling.fine_severity == 100


def test_calibrate_command_is_registered():
    args = build_parser().parse_args(["calibrate", "--type", "protan", "--output", "out.json", "--strength", "60"])
    assert args.cvd_type == "protan"
    assert args.output == "out.json"
    assert args.strength == 60
