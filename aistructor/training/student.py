"""A learner's record: who they are, every lesson, and how each skill is going.

Stored as one JSON file per learner in a folder (default: ./students).
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import asdict, dataclass, field
from typing import Optional

from .curriculum import MIN_HOURS, SKILLS, STAGES

LEARNER_TYPES = {"new": ("متعلّم جديد", "New learner"),
                 "licensed": ("يحمل رخصة من بلده", "Holds a licence from another country")}


@dataclass
class Student:
    id: str
    name: str
    kind: str = "new"  # "new" or "licensed"
    gender: str = "male"  # "male" or "female": who teaches, and how the learner is spoken to
    stage: int = 1
    lessons: list = field(default_factory=list)
    mastery: dict = field(default_factory=dict)  # skill -> 0..1
    stages_passed: list = field(default_factory=list)

    @property
    def hours(self) -> float:
        return round(sum(l.get("duration_s", 0) for l in self.lessons) / 3600, 2)

    def readiness(self, language: str = "ar") -> dict:
        """Ready for the real test: enough hours, mock test passed, every skill mastered."""
        ar = language == "ar"
        missing = []
        if self.hours < MIN_HOURS:
            missing.append((f"ساعات الشارع {self.hours:g} من {MIN_HOURS:g}" if ar
                            else f"street hours {self.hours:g} of {MIN_HOURS:g}"))
        weak = [k for k in SKILLS if self.mastery.get(k, 0) < 0.8]
        for k in weak:
            missing.append((f"مهارة غير متقنة: {SKILLS[k].ar}" if ar else f"skill not mastered: {SKILLS[k].en}"))
        if "mock_test" not in self.stages_passed:
            missing.append("لم يجتز الفحص التجريبي بعد" if ar else "mock test not passed yet")
        return {"ready": not missing, "missing": missing}


class StudentStore:
    def __init__(self, folder: str = "students"):
        self.folder = folder
        os.makedirs(folder, exist_ok=True)

    def _path(self, sid: str) -> str:
        return os.path.join(self.folder, f"{sid}.json")

    @staticmethod
    def make_id(name: str) -> str:
        slug = re.sub(r"\W+", "-", name.lower()).strip("-")  # Arabic names keep their letters
        return slug or f"student-{int(time.time())}"

    def list(self) -> list[Student]:
        out = []
        for f in sorted(os.listdir(self.folder)):
            if f.endswith(".json"):
                out.append(self.get(f[:-5]))
        return [s for s in out if s]

    def get(self, sid: str) -> Optional[Student]:
        p = self._path(sid)
        if not os.path.exists(p):
            return None
        with open(p, encoding="utf-8") as f:
            return Student(**json.load(f))

    def create(self, name: str, kind: str = "new", gender: str = "male") -> Student:
        sid = self.make_id(name)
        if self.get(sid):
            sid = f"{sid}-{int(time.time()) % 10000}"
        s = Student(id=sid, name=name, kind=kind if kind in LEARNER_TYPES else "new",
                    gender="female" if gender == "female" else "male")
        self.save(s)
        return s

    def save(self, s: Student) -> None:
        with open(self._path(s.id), "w", encoding="utf-8") as f:
            json.dump(asdict(s), f, ensure_ascii=False, indent=2)
