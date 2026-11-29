"""Trip report: ready for the road test or not, and what to fix.

The Abu Dhabi road test has no points: you pass or you fail. So the report
does the same. A DANGER event is a mistake that fails the test; a WARN
event is something to practise. Ready means no failing mistake was seen.
"""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field

from .messages import NOT_CHECKED, VERDICT
from .types import Event, Severity


@dataclass
class TripReport:
    duration_s: float
    events: list[Event] = field(default_factory=list)
    frames: int = 0
    language: str = "ar"

    @property
    def fails(self) -> list[Event]:
        return [e for e in self.events if e.severity == Severity.DANGER]

    @property
    def practice(self) -> list[Event]:
        return [e for e in self.events if e.severity == Severity.WARN]

    @property
    def ready(self) -> bool:
        return not self.fails

    @property
    def verdict(self) -> str:
        return VERDICT.get(self.language, VERDICT["en"])[self.ready]

    def counts(self) -> dict[str, int]:
        return dict(Counter(e.type.value for e in self.events))

    def to_dict(self) -> dict:
        return {
            "duration_s": round(self.duration_s, 2),
            "frames": self.frames,
            "ready": self.ready,
            "verdict": self.verdict,
            "fails": [e.to_dict() for e in self.fails],
            "practice": [e.to_dict() for e in self.practice],
            "counts": self.counts(),
            "not_checked": NOT_CHECKED.get(self.language, NOT_CHECKED["en"]),
        }

    def to_json(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)
