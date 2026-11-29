"""Find the vehicle directly ahead and estimate its distance and time to collision.

Distance uses the pinhole model: distance = focal_px * real_height / pixel_height.
Time to collision uses how fast the car's image grows: TTC = h / (dh/dt).
Both work from a single camera with no calibration beyond the field of view,
so they are approximate — good for coaching, not for safety-critical control.
"""
from __future__ import annotations

import math
from collections import defaultdict, deque
from typing import Optional

from ..types import Detection, LaneEstimate, LeadVehicle
from .detector import VEHICLES


def focal_px(frame_width: int, hfov_deg: float) -> float:
    return (frame_width / 2) / math.tan(math.radians(hfov_deg) / 2)


class LeadTracker:
    def __init__(self, hfov_deg: float = 70.0, vehicle_height_m: float = 1.5,
                 corridor_width: float = 0.30, history_s: float = 0.6, hood_line: float = 1.0):
        self.hfov_deg = hfov_deg
        self.vehicle_height_m = vehicle_height_m
        self.corridor_width = corridor_width
        self.history_s = history_s
        self.hood_line = hood_line
        self._heights: dict[int, deque] = defaultdict(lambda: deque(maxlen=120))

    def _in_corridor(self, d: Detection, w: int, lanes: LaneEstimate) -> bool:
        x, y = d.bottom_center
        if lanes.found:
            (lx1, ly1, lx2, ly2), (rx1, ry1, rx2, ry2) = lanes.left, lanes.right

            def x_at(x1, y1, x2, y2, yy):
                return x1 if y1 == y2 else x1 + (x2 - x1) * (yy - y1) / (y2 - y1)

            return x_at(lx1, ly1, lx2, ly2, y) <= x <= x_at(rx1, ry1, rx2, ry2, y)
        half = self.corridor_width * w / 2
        return abs(x - w / 2) <= half

    def _ttc(self, track_id: Optional[int], h: float, t: float) -> Optional[float]:
        if track_id is None:
            return None
        hist = self._heights[track_id]
        hist.append((t, h))
        old = [(tt, hh) for tt, hh in hist if t - tt >= self.history_s]
        if not old:
            return None
        t0, h0 = old[-1]
        dt = t - t0
        growth = (h - h0) / dt  # pixels per second
        if growth <= 0.5:  # not closing in (or noise)
            return None
        return h / growth

    def update(self, detections: list[Detection], lanes: LaneEstimate,
               frame_size: tuple[int, int], t: float, speed_kmh: Optional[float] = None) -> Optional[LeadVehicle]:
        w, h = frame_size
        candidates = [d for d in detections if d.label in VEHICLES and self._in_corridor(d, w, lanes)]
        # keep history for every tracked vehicle, not just the lead
        for d in detections:
            if d.track_id is not None and d.label in VEHICLES and d not in candidates:
                self._heights[d.track_id].append((t, d.height))
        if not candidates:
            return None
        lead = max(candidates, key=lambda d: d.box[3])  # lowest box bottom = closest
        distance = focal_px(w, self.hfov_deg) * self.vehicle_height_m / max(lead.height, 1.0)
        ttc = self._ttc(lead.track_id, lead.height, t)
        headway = None
        if speed_kmh and speed_kmh > 5:
            headway = distance / (speed_kmh / 3.6)
        gap = (self.hood_line * h - lead.box[3]) / h
        return LeadVehicle(detection=lead, distance_m=round(distance, 1),
                           ttc_s=None if ttc is None else round(ttc, 2),
                           headway_s=None if headway is None else round(headway, 2),
                           ground_gap=round(gap, 3))
