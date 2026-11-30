"""User profiles. A profile selects a deficiency model and a recoloring amount.

It does not store a clinical diagnosis. Severity is the Machado et al. (2009)
model parameter, where 100 means their dichromacy matrix and 0 means no
deficiency. Strength is the fraction of the Fidaner redistribution that is added.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np

from colorsight.core.matrices import normalize_cvd_type

FORMAT_VERSION = 1


class ProfileError(ValueError):
    """A profile file or field cannot be used."""


@dataclass(slots=True)
class Profile:
    cvd_type: str
    severity_percent: float = 100.0
    strength_percent: float = 100.0
    name: str = "untitled"
    notes: str = ""

    def __post_init__(self) -> None:
        self.cvd_type = normalize_cvd_type(self.cvd_type)
        self.severity_percent = _percent("severity_percent", self.severity_percent)
        self.strength_percent = _percent("strength_percent", self.strength_percent)
        self.name = str(self.name)
        self.notes = str(self.notes)

    @property
    def severity(self) -> float:
        return self.severity_percent / 100.0

    @property
    def strength(self) -> float:
        return self.strength_percent / 100.0

    def to_dict(self) -> dict:
        return {
            "format_version": FORMAT_VERSION,
            "name": self.name,
            "cvd_type": self.cvd_type,
            "severity_percent": self.severity_percent,
            "strength_percent": self.strength_percent,
            "notes": self.notes,
        }

    def adjusted(self, **changes: object) -> "Profile":
        data = self.to_dict()
        data.update(changes)
        return Profile.from_dict(data)

    def save(self, path: str | Path) -> None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(self.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    @classmethod
    def from_dict(cls, data: dict) -> "Profile":
        if not isinstance(data, dict):
            raise ProfileError("프로필 JSON은 객체여야 합니다.")
        version = data.get("format_version", FORMAT_VERSION)
        if version != FORMAT_VERSION:
            raise ProfileError(f"지원하지 않는 프로필 버전입니다: {version}")
        try:
            return cls(
                cvd_type=data["cvd_type"],
                severity_percent=data.get("severity_percent", 100),
                strength_percent=data.get("strength_percent", 100),
                name=data.get("name", "untitled"),
                notes=data.get("notes", ""),
            )
        except KeyError as exc:
            raise ProfileError("프로필에 cvd_type이 없습니다.") from exc
        except ValueError as exc:
            raise ProfileError(str(exc)) from exc

    @classmethod
    def load(cls, path: str | Path) -> "Profile":
        target = Path(path)
        if not target.is_file():
            raise ProfileError(f"프로필 파일을 찾을 수 없습니다: {target}")
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ProfileError(f"프로필 JSON을 읽을 수 없습니다: {target}") from exc
        return cls.from_dict(data)


def _percent(name: str, value: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name}은 숫자여야 합니다.") from exc
    if not np.isfinite(number) or number < 0.0 or number > 100.0:
        raise ValueError(f"{name}은 0 이상 100 이하여야 합니다.")
    return number
