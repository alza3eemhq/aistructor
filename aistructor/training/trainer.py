"""The instructor's voice during the lesson: a briefing, prompts before the
hard moments, praise when it is done right, and the stage's reminder now and
then. Corrections for mistakes come from the rules; this adds the teaching.

In the mock test the trainer stays quiet, like the real examiner.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from ..types import FrameResult
from .curriculum import Stage
from .signs import GROUPS, SIGNS


@dataclass
class Cue:
    t: float
    key: str
    kind: str  # "brief", "prompt", "praise", "reminder"
    text: str
    say: str = ""  # what is spoken out loud, in the Emirati dialect; the written text stays Fusha

    def to_dict(self) -> dict:
        return {"t": round(self.t, 2), "key": self.key, "kind": self.kind, "text": self.text}


PROMPTS = {
    "light_ahead": ("إشارة ضوئية أمامك، خفّف السرعة واستعدّ للتوقّف.", "Traffic light ahead: ease off and be ready to stop."),
    "stop_ahead": ("إشارة قف أمامك، يجب التوقّف التامّ.", "Stop sign ahead: you must stop completely."),
    "praise_check": ("أحسنت، نظرت في المرآة والتفتّ قبل التحرّك.", "Well done: mirror and shoulder check before moving."),
    "praise_red": ("أحسنت، توقّفت عند الإشارة الحمراء.", "Well done: you stopped at the red light."),
    "praise_amber": ("أحسنت، توقّفت عند الإشارة الصفراء.", "Well done: you stopped on amber."),
    "praise_stop": ("أحسنت، توقّفت توقّفًا تامًّا عند إشارة قف.", "Well done: a full stop at the stop sign."),
}


class Trainer:
    def __init__(self, stage: Stage, language: str = "ar", cooldown_s: float = 20.0, min_gap_s: float = 4.0,
                 reminder_every_s: float = 120.0, config=None):
        self.stage = stage
        self.ar = language == "ar"
        self.quiet = stage.key == "mock_test"
        self.cooldown_s, self.min_gap_s, self.reminder_every_s = cooldown_s, min_gap_s, reminder_every_s
        self.light_prompt_size = 0.035
        self.close = config.light_close if config else 0.06
        self.cues: list[Cue] = []
        self._last: dict[str, float] = {}
        self._last_any = float("-inf")
        self._last_event_t = 0.0
        self._light_waiting: Optional[str] = None  # colour of a close light we were stopped at
        self.seen = {"light": 0, "stop": 0, "checked_moves": 0}
        self.signs_prompted = 0
        self.name: Optional[str] = None  # the learner's name, for the greeting
        self.female = False  # a female learner is spoken to as one, by a female instructor

    def _say(self, t, key, kind, text, force=False, say: str = "") -> Optional[Cue]:
        if self.quiet and kind != "brief":
            return None
        if not force and (t - self._last.get(key, float("-inf")) < self.cooldown_s or t - self._last_any < self.min_gap_s):
            return None
        cue = Cue(t, key, kind, text, say if self.ar else "")
        self.cues.append(cue)
        self._last[key], self._last_any = t, t
        return cue

    def _spoken(self, key):
        from ..speech import prompt
        return prompt(key, self.female)

    def _pick(self, key):
        ar, en = PROMPTS[key]
        return ar if self.ar else en

    def start(self) -> Cue:
        from ..speech import greeting
        return self._say(0.0, "brief", "brief", self.stage.briefing_ar if self.ar else self.stage.briefing_en, force=True,
                         say=greeting(self.stage.key, self.name, self.female))

    def update(self, r: FrameResult) -> list[Cue]:
        p, t, out = r.perception, r.perception.t, []
        if r.started:
            self._last_event_t = t
            self._last_any = t  # the correction is being spoken; do not talk over it
        s = p.signals

        if s.light and s.light_size >= self.light_prompt_size:
            if "light" not in self._last or t - self._last["light"] > self.cooldown_s:
                self.seen["light"] += 1
            self._last["light"] = t
            if s.light in ("red", "yellow") and s.light_size < self.close and p.moving is not False:
                out.append(self._say(t, "light_ahead", "prompt", self._pick("light_ahead"), say=self._spoken("light_ahead")))
            if s.light in ("red", "yellow") and s.light_size >= self.close and p.moving is False:
                self._light_waiting = s.light
        if self._light_waiting and p.moving is True and (not s.light or s.light == "green"):
            out.append(self._say(t, "praise_light", "praise",
                                 self._pick(k := "praise_red" if self._light_waiting == "red" else "praise_amber"),
                                 say=self._spoken(k)))
            self._light_waiting = None

        if s.stop_sign_size >= 0.04:
            if "stop" not in self._last or t - self._last["stop"] > self.cooldown_s:
                self.seen["stop"] += 1
            self._last["stop"] = t
            out.append(self._say(t, "stop_ahead", "prompt", self._pick("stop_ahead"), say=self._spoken("stop_ahead")))

        for sg in p.signs:
            if sg.size < 0.03 or sg.group not in GROUPS:
                continue
            known = SIGNS.get(sg.code) if sg.code is not None else None
            if known and (known.action_ar if self.ar else known.action_en):
                text = (f"{known.ar}: {known.action_ar}" if self.ar else f"{known.en}: {known.action_en}")
                out.append(self._say(t, f"sign_{sg.code}", "prompt", text))
            else:
                g = GROUPS[sg.group]
                out.append(self._say(t, f"sign_{sg.group}", "prompt", g.prompt_ar if self.ar else g.prompt_en))

        if p.stop_sign_ok:
            out.append(self.praised_stop_sign(t))

        if p.checked_move:
            self.seen["checked_moves"] += 1
            out.append(self._say(t, "praise_check", "praise", self._pick("praise_check"), force=True,
                                 say=self._spoken("praise_check")))

        reminder = self.stage.reminder_ar if self.ar else self.stage.reminder_en
        if reminder and t - max(self._last_event_t, self._last.get("reminder", 0.0)) >= self.reminder_every_s:
            from ..speech import reminder as spoken_reminder
            out.append(self._say(t, "reminder", "reminder", reminder, say=spoken_reminder(self.stage.key, self.female)))
        return [c for c in out if c]

    def praised_stop_sign(self, t: float) -> Optional[Cue]:
        return self._say(t, "praise_stop", "praise", self._pick("praise_stop"), say=self._spoken("praise_stop"))
