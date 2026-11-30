"""The instructor is in charge; the learner carries out.

It gives every decision as an instruction and checks it was carried out, in
time and correctly:
- directions along the planned route: turns, roundabout exits with the lane to take
- tasks: move into the left/right lane, pull over on the right, move off
An instruction not carried out is a mistake to practise; carrying it out
unsafely (no mirror check, over a solid line) is already a test-failing
mistake from the rules.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .. import speech as spoken
from ..types import Event, EventType, Perception, Severity
from .geo import dist, point_segment_dist
from .planner import Maneuver, Route

ANNOUNCE_FAR, ANNOUNCE_NEAR = 300.0, 80.0


@dataclass
class Command:
    kind: str  # "lane_change", "pull_over", "move_off"
    side: str
    t: float
    deadline: float
    done: bool = False


class Instructor:
    def __init__(self, route: Optional[Route], stage_key: str, language: str = "ar", config=None,
                 lane_every_s: float = 150.0, pull_over_every_s: float = 300.0):
        self.route = route
        self.stage = stage_key
        self.lang = language
        self.c = config
        self.lane_every_s = lane_every_s if stage_key in ("observation", "test_route", "mock_test") else None
        self.pull_every_s = pull_over_every_s if stage_key in ("basics", "test_route", "mock_test") else None
        self.cmd: Optional[Command] = None
        self._last_cmd_t = 0.0
        self._stopped_since: Optional[float] = None
        self._lane_side = "left"
        # route progress
        self._seg = 0
        self._next = 0
        self._said: set = set()
        self._off_since: Optional[float] = None
        self.off_route = False
        self.given: list[dict] = []  # every instruction given, and whether it was carried out
        self.position = None
        self.female = False  # speak to a female learner as one

    # ---------- what the instructor says ----------
    def _cue(self, t, key, text, say: str = ""):
        from ..training.trainer import Cue
        return Cue(t, key, "command", text, say if self.lang == "ar" else "")

    def _event(self, t, kind, detail) -> Event:
        from ..messages import message_for
        e = Event(EventType.INSTRUCTION_NOT_FOLLOWED, Severity.WARN, t, t + 0.1, detail)
        e.message = message_for(e, self.lang)
        return e

    # ---------- route ----------
    def _progress(self, pos, t):
        coords = self.route.coords
        # move forward along the route only, taking the first segment we are on: the route is a loop,
        # so its end lies next to its start
        window = range(self._seg, min(self._seg + 8, len(coords) - 1))
        if self.off_route:  # lost: look along the rest of the route to rejoin it
            window = range(self._seg, len(coords) - 1)
        best = (1e9, self._seg, 0.0)
        for i in window:
            d, f = point_segment_dist(pos, coords[i], coords[i + 1])
            if d < 25:
                best = (d, i, f)
                break
            if d < best[0]:
                best = (d, i, f)
        d, i, f = best
        if d > 40:
            self._off_since = self._off_since if self._off_since is not None else t
            self.off_route = t - self._off_since > 4
        else:
            self._off_since, self.off_route = None, False
            self._seg = i
        return d

    def _ahead_m(self, pos, index: int) -> float:
        coords = self.route.coords
        if index <= self._seg:
            return 0.0
        total = dist(pos, coords[self._seg + 1])
        for k in range(self._seg + 1, index):
            total += dist(coords[k], coords[k + 1])
        return total

    def _route(self, pos, t, cues, events):
        self._progress(pos, t)
        mans = self.route.maneuvers
        while self._next < len(mans) and mans[self._next].index <= self._seg:
            m = mans[self._next]
            self.given.append({"t": round(t, 1), "kind": m.kind, "text": m.text(self.lang), "done": not self.off_route})
            if self.off_route:
                events.append(self._event(t, "route", {"instruction": m.text(self.lang)}))
            self._next += 1
        if self._next >= len(mans):
            return
        m = mans[self._next]
        ahead = self._ahead_m(pos, m.index)
        if m.kind == "arrive":
            if ahead <= ANNOUNCE_NEAR and ("arrive",) not in self._said:
                self._said.add(("arrive",))
                cues.append(self._cue(t, "arrive", m.text(self.lang), spoken.maneuver(m, female=self.female)))
            return
        if ahead <= ANNOUNCE_FAR and (self._next, "far") not in self._said and ahead > ANNOUNCE_NEAR + 40:
            self._said.add((self._next, "far"))
            cues.append(self._cue(t, f"route_{self._next}", m.text(self.lang, metres=ahead),
                                  spoken.maneuver(m, metres=ahead, female=self.female)))
        if ahead <= ANNOUNCE_NEAR and (self._next, "near") not in self._said:
            self._said.add((self._next, "near"))
            cues.append(self._cue(t, f"route_{self._next}_now", m.text(self.lang), spoken.maneuver(m, female=self.female)))
        if self.off_route and ("off", self._seg) not in self._said:
            self._said.add(("off", self._seg))
            cues.append(self._cue(t, "off_route", "لقد خرجت عن الطريق المحدّد، اتبع توجيهاتي للعودة." if self.lang == "ar"
                                  else "You have left the route; follow my directions back.",
                                  spoken.prompt("off_route", self.female)))

    # ---------- tasks ----------
    def _tasks(self, p: Perception, t, last_check, cues, events):
        moving = p.moving
        if moving is False:
            self._stopped_since = self._stopped_since if self._stopped_since is not None else t
        else:
            self._stopped_since = None
        cmd = self.cmd
        if cmd and not cmd.done:
            off = p.lanes.offset
            if cmd.kind == "lane_change" and off is not None and (off <= -0.85 if cmd.side == "left" else off >= 0.85):
                cmd.done = True
            elif cmd.kind == "pull_over" and self._stopped_since is not None and t - self._stopped_since >= 2:
                cmd.done = True
                self.cmd = Command("move_off", "left", t + 5, t + 35)  # say "move off" after a short wait
            elif cmd.kind == "move_off" and t >= cmd.t and moving is True:
                cmd.done = True
                if last_check is not None and last_check.get("left", float("-inf")) < t - 3:
                    from ..messages import message_for
                    e = Event(EventType.NO_MIRROR_CHECK, Severity.DANGER, t, t + 0.1, {"side": "left", "task": "move_off"})
                    e.message = message_for(e, self.lang)
                    events.append(e)
            if cmd.kind == "move_off" and t >= cmd.t and ("move_off", cmd.t) not in self._said:
                self._said.add(("move_off", cmd.t))
                m = Maneuver(0, 0, 0, "move_off")
                cues.append(self._cue(t, "move_off", m.text(self.lang), spoken.maneuver(m, female=self.female)))
            if self.cmd is cmd and not cmd.done and t > cmd.deadline:
                events.append(self._event(t, cmd.kind, {"task": cmd.kind, "side": cmd.side}))
                cmd.done = True
            if self.cmd is cmd and cmd.done:
                self.given.append({"t": round(t, 1), "kind": cmd.kind, "side": cmd.side,
                                   "done": cmd.kind != "move_off" or moving is True})
                self._last_cmd_t = t
                self.cmd = None
            return
        if self.cmd and self.cmd.kind == "move_off":
            return
        if moving is not True or t - self._last_cmd_t < 30:
            return
        two_lines = p.lanes.found and p.lanes.left_solid is False or p.lanes.right_solid is False
        if self.lane_every_s and t - self._last_cmd_t >= self.lane_every_s and two_lines:
            side = "left" if p.lanes.left_solid is False else "right"
            self.cmd = Command("lane_change", side, t, t + 20)
            m = Maneuver(0, 0, 0, "lane_change", side)
            cues.append(self._cue(t, "lane_change", m.text(self.lang), spoken.maneuver(m, female=self.female)))
        elif self.pull_every_s and t - self._last_cmd_t >= self.pull_every_s:
            self.cmd = Command("pull_over", "right", t, t + 45)
            m = Maneuver(0, 0, 0, "pull_over")
            cues.append(self._cue(t, "pull_over", m.text(self.lang), spoken.maneuver(m, female=self.female)))

    def update(self, p: Perception, t: float, position=None, last_check: Optional[dict] = None):
        cues, events = [], []
        self.position = position
        if self.route and position is not None:
            self._route(position, t, cues, events)
        self._tasks(p, t, last_check, cues, events)
        return cues, events

    def coming_up(self) -> tuple:
        """The next route instruction (in Arabic) and how far ahead it is, or (None, None)."""
        if not self.route or self.position is None or self._next >= len(self.route.maneuvers):
            return None, None
        m = self.route.maneuvers[self._next]
        return m.text("ar"), self._ahead_m(self.position, m.index)

    def busy(self) -> bool:
        """Too busy to chat: a task under way, or a junction or roundabout close ahead."""
        if self.cmd and not self.cmd.done:
            return True
        _, ahead = self.coming_up()
        return ahead is not None and ahead < 150

    def summary(self) -> dict:
        done = sum(1 for g in self.given if g["done"])
        return {"given": len(self.given), "carried_out": done, "instructions": self.given,
                "route": None if not self.route else {"length_m": round(self.route.length_m),
                                                      "roundabouts": self.route.roundabouts,
                                                      "signals": self.route.signals}}
