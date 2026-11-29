"""Turns per-frame conditions into events a driver can act on.

A raw detector flickers. The engine only reports a condition once it has lasted
`min_duration_s`, keeps it open through short gaps, and stays quiet for
`cooldown_s` after an event so the coach does not nag.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from ..config import CoachConfig
from ..types import Condition, Event, EventType, Severity


@dataclass
class _State:
    first_seen: Optional[float] = None
    last_seen: Optional[float] = None
    severity: Severity = Severity.WARN
    detail: dict = None
    event: Optional[Event] = None
    quiet_until: float = -1.0


class EventEngine:
    def __init__(self, config: CoachConfig):
        self.c = config
        self._state: dict[EventType, _State] = {}
        self.history: list[Event] = []

    def update(self, conditions: list[Condition], t: float) -> tuple[list[Event], list[Event]]:
        """Returns (active events, events that started in this frame)."""
        started: list[Event] = []
        seen = {c.type: c for c in conditions}
        for etype in set(self._state) | set(seen):
            st = self._state.setdefault(etype, _State())
            cond = seen.get(etype)
            if cond:
                if st.first_seen is None:
                    st.first_seen = t
                st.last_seen = t
                if st.event is None or cond.severity.rank > st.severity.rank:
                    st.severity, st.detail = cond.severity, cond.detail
                if st.event is not None and cond.severity.rank > st.event.severity.rank:
                    st.event.severity, st.event.detail = cond.severity, cond.detail  # escalate
                if st.event is None and t - st.first_seen >= self.c.min_duration_s and t >= st.quiet_until:
                    st.event = Event(type=etype, severity=st.severity, t_start=st.first_seen, detail=dict(st.detail))
                    self.history.append(st.event)
                    started.append(st.event)
            elif st.last_seen is not None and t - st.last_seen > self.c.end_grace_s:
                if st.event is not None:
                    st.event.t_end = st.last_seen
                    st.quiet_until = st.last_seen + self.c.cooldown_s
                st.first_seen = st.last_seen = st.event = None
        active = [s.event for s in self._state.values() if s.event is not None]
        return active, started

    def close(self, t: float) -> None:
        for st in self._state.values():
            if st.event is not None and st.event.t_end is None:
                st.event.t_end = st.last_seen if st.last_seen is not None else t
