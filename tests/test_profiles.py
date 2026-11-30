import json

import pytest

from colorsight.profiles.profile import Profile, ProfileError


def test_profile_roundtrip(tmp_path):
    path = tmp_path / "person.json"
    Profile("protanomaly", 40, 75, name="trial", notes="선호값").save(path)
    loaded = Profile.load(path)
    assert loaded.cvd_type == "protan"
    assert loaded.severity_percent == 40
    assert loaded.strength_percent == 75
    assert loaded.name == "trial"
    assert json.loads(path.read_text(encoding="utf-8"))["format_version"] == 1


def test_profile_rejects_bad_files(tmp_path):
    missing = tmp_path / "nope.json"
    with pytest.raises(ProfileError):
        Profile.load(missing)
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    with pytest.raises(ProfileError):
        Profile.load(broken)
    incomplete = tmp_path / "incomplete.json"
    incomplete.write_text('{"format_version": 1}', encoding="utf-8")
    with pytest.raises(ProfileError):
        Profile.load(incomplete)


def test_profile_rejects_out_of_range_strength():
    with pytest.raises(ProfileError):
        Profile.from_dict({"format_version": 1, "cvd_type": "deutan", "strength_percent": 140})
    with pytest.raises(ValueError):
        Profile("deutan", severity_percent=-1, strength_percent=10)
