"""Rules that turn one frame's perception into risky conditions.

Each rule is a small pure function, so it is easy to test and to add new ones.
"""
from __future__ import annotations

from typing import Callable, Optional

from ..config import CoachConfig
from ..types import Condition, EventType, Perception, Severity

Rule = Callable[[Perception, CoachConfig], Optional[Condition]]


def collision_risk(p: Perception, c: CoachConfig) -> Optional[Condition]:
    if not p.lead or p.lead.ttc_s is None:
        return None
    ttc = p.lead.ttc_s
    if ttc <= c.ttc_danger_s:
        return Condition(EventType.COLLISION_RISK, Severity.DANGER, {"ttc_s": ttc, "distance_m": p.lead.distance_m})
    if ttc <= c.ttc_warn_s:
        return Condition(EventType.COLLISION_RISK, Severity.WARN, {"ttc_s": ttc, "distance_m": p.lead.distance_m})
    return None


def following_too_close(p: Perception, c: CoachConfig) -> Optional[Condition]:
    if not p.lead:
        return None
    if p.lead.headway_s is not None:  # own speed known: use the time gap
        gap = p.lead.headway_s
        if gap <= c.headway_danger_s:
            return Condition(EventType.FOLLOWING_TOO_CLOSE, Severity.DANGER, {"headway_s": gap})
        if gap <= c.headway_warn_s:
            return Condition(EventType.FOLLOWING_TOO_CLOSE, Severity.WARN, {"headway_s": gap})
        return None
    d = p.lead.distance_m  # no speed: fall back to distance
    if d <= c.distance_danger_m:
        return Condition(EventType.FOLLOWING_TOO_CLOSE, Severity.DANGER, {"distance_m": d})
    if d <= c.distance_warn_m:
        return Condition(EventType.FOLLOWING_TOO_CLOSE, Severity.WARN, {"distance_m": d})
    return None


def lane_departure(p: Perception, c: CoachConfig) -> Optional[Condition]:
    off = p.lanes.offset
    if off is None or abs(off) < c.lane_offset_warn:
        return None
    sev = Severity.DANGER if abs(off) >= c.lane_offset_danger else Severity.WARN
    return Condition(EventType.LANE_DEPARTURE, sev,
                     {"offset": round(off, 2), "side": "right" if off > 0 else "left"})


def solid_line(p: Perception, c: CoachConfig) -> Optional[Condition]:
    """Crossing a solid line between lanes is prohibited (UAE road rules, road markings)."""
    off = p.lanes.offset
    if off is None or abs(off) < c.lane_offset_danger:
        return None
    side = "right" if off > 0 else "left"
    if getattr(p.lanes, f"{side}_solid") is not True:
        return None
    return Condition(EventType.SOLID_LINE, Severity.DANGER, {"side": side})


def unsafe_lane_change(p: Perception, c: CoachConfig) -> Optional[Condition]:
    """Drifting toward a side while a vehicle sits in that blind spot."""
    off = p.lanes.offset
    if off is None or abs(off) < c.lane_offset_warn:
        return None
    side = "right" if off > 0 else "left"
    if not p.blind_spot.get(side):
        return None
    return Condition(EventType.UNSAFE_LANE_CHANGE, Severity.DANGER, {"side": side, "offset": round(off, 2)})


def no_mirror_check(p: Perception, c: CoachConfig) -> Optional[Condition]:
    """Moving toward a side without first checking the mirror and the blind spot on that side."""
    if not p.unchecked_move:
        return None
    return Condition(EventType.NO_MIRROR_CHECK, Severity.DANGER, {"side": p.unchecked_move})


def traffic_light(p: Perception, c: CoachConfig) -> Optional[Condition]:
    """Going on at a red light fails. On amber the instructor's rule is: better to stop."""
    s = p.signals
    if not s.light or s.light_size < c.light_close or p.moving is not True:
        return None
    if s.light == "red":
        return Condition(EventType.RED_LIGHT, Severity.DANGER, {"light_size": s.light_size})
    if s.light == "yellow":
        return Condition(EventType.YELLOW_LIGHT, Severity.WARN, {"light_size": s.light_size})
    return None


def stop_sign(p: Perception, c: CoachConfig) -> Optional[Condition]:
    if not p.stop_sign_run:
        return None
    return Condition(EventType.STOP_SIGN, Severity.DANGER, {})


def stopped_too_close(p: Perception, c: CoachConfig) -> Optional[Condition]:
    """Stopped behind a car, you should still see its tyres and a bit of the road."""
    if not p.lead or p.lead.ground_gap is None:
        return None
    if p.lead.ttc_s is not None:  # still closing in: collision_risk handles it
        return None
    if p.speed_kmh is not None and p.speed_kmh > 5:  # moving: following_too_close handles it
        return None
    if p.lead.ground_gap >= c.stop_gap_min:
        return None
    return Condition(EventType.STOPPED_TOO_CLOSE, Severity.WARN,
                     {"ground_gap": p.lead.ground_gap, "distance_m": p.lead.distance_m})


def pedestrian_ahead(p: Perception, c: CoachConfig) -> Optional[Condition]:
    w, h = p.frame_size
    for d in p.detections:
        if d.label != "person":
            continue
        x, _ = d.bottom_center
        if abs(x - w / 2) < 0.25 * w and d.height / h >= c.pedestrian_min_height:
            return Condition(EventType.PEDESTRIAN_AHEAD, Severity.DANGER, {"height_ratio": round(d.height / h, 2)})
    return None


DEFAULT_RULES: list[Rule] = [collision_risk, following_too_close, stopped_too_close,
                             lane_departure, solid_line, unsafe_lane_change, no_mirror_check, pedestrian_ahead,
                             traffic_light, stop_sign]


def evaluate(p: Perception, c: CoachConfig, rules: list[Rule] = DEFAULT_RULES) -> list[Condition]:
    out = [cond for r in rules if (cond := r(p, c)) is not None]
    # collision risk already covers following too close: keep the stronger message
    types = {x.type for x in out}
    if EventType.COLLISION_RISK in types or EventType.STOPPED_TOO_CLOSE in types:
        out = [x for x in out if x.type != EventType.FOLLOWING_TOO_CLOSE]
    if {EventType.UNSAFE_LANE_CHANGE, EventType.NO_MIRROR_CHECK, EventType.SOLID_LINE} & {x.type for x in out}:
        out = [x for x in out if x.type != EventType.LANE_DEPARTURE]
    return out
