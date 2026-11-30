"""Draws what the coach sees on top of the video frame."""
from __future__ import annotations

import cv2
import numpy as np

from .messages import SHORT_LABEL
from .types import FrameResult, Severity

GREEN = (94, 211, 63)  # BGR of the brand green #3FD35E
AMBER = (0, 176, 255)
RED = (60, 60, 235)
WHITE = (245, 245, 245)
DARK = (11, 11, 11)

SEVERITY_COLOR = {Severity.INFO: GREEN, Severity.WARN: AMBER, Severity.DANGER: RED}


def draw(frame: np.ndarray, r: FrameResult) -> np.ndarray:
    out = frame.copy()
    p = r.perception
    h, w = out.shape[:2]

    # lane area
    if p.lanes.found:
        l, rt = p.lanes.left, p.lanes.right
        poly = np.array([[l[0], l[1]], [l[2], l[3]], [rt[2], rt[3]], [rt[0], rt[1]]], dtype=np.int32)
        overlay = out.copy()
        cv2.fillPoly(overlay, [poly], GREEN)
        out = cv2.addWeighted(overlay, 0.18, out, 0.82, 0)
        for ln in (l, rt):
            cv2.line(out, (ln[0], ln[1]), (ln[2], ln[3]), GREEN, 3, cv2.LINE_AA)

    # road users and traffic control
    lead_box = p.lead.detection.box if p.lead else None
    for d in p.detections:
        if d.label in ("traffic light", "stop sign"):
            x1, y1, x2, y2 = map(int, d.box)
            cv2.rectangle(out, (x1, y1), (x2, y2), AMBER, 2, cv2.LINE_AA)
            continue
        x1, y1, x2, y2 = map(int, d.box)
        is_lead = d.box == lead_box
        color = GREEN if is_lead else WHITE
        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2 if is_lead else 1, cv2.LINE_AA)
        if is_lead:
            label = f"{p.lead.distance_m:.0f} m"
            if p.lead.ttc_s is not None:
                label += f"  TTC {p.lead.ttc_s:.1f}s"
            _tag(out, label, (x1, max(y1 - 8, 16)), GREEN)

    for s in p.signs:
        x1, y1, x2, y2 = map(int, s.box)
        cv2.rectangle(out, (x1, y1), (x2, y2), AMBER, 2, cv2.LINE_AA)
        _tag(out, s.group + (f" #{s.code}" if s.code is not None else ""), (x1, max(y1 - 6, 14)), AMBER, scale=0.45)

    # active events banner
    y = 34
    for ev in sorted(r.active, key=lambda e: -e.severity.rank):
        _tag(out, SHORT_LABEL[ev.type], (16, y), SEVERITY_COLOR[ev.severity], scale=0.8)
        y += 36

    # HUD
    hud = []
    if p.lanes.offset is not None:
        hud.append(f"lane offset {p.lanes.offset:+.2f}")
    if p.signals.light:
        hud.append(f"light {p.signals.light}")
    if p.moving is not None:
        hud.append("moving" if p.moving else "stopped")
    if p.gaze:
        hud.append(f"driver looks {p.gaze}")
    for side, busy in sorted(p.blind_spot.items()):
        hud.append(f"{side} blind spot {'BUSY' if busy else 'clear'}")
    if p.speed_kmh is not None:
        hud.append(f"{p.speed_kmh:.0f} km/h")
    hud.append(f"t {p.t:5.1f}s")
    _tag(out, "  |  ".join(hud), (16, h - 16), WHITE, scale=0.5)
    return out


def _tag(img, text, org, color, scale=0.55):
    (tw, th), base = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, 1 if scale < 0.7 else 2)
    x, y = org
    cv2.rectangle(img, (x - 4, y - th - 6), (x + tw + 4, y + base), DARK, -1)
    cv2.putText(img, text, (x, y - 2), cv2.FONT_HERSHEY_SIMPLEX, scale, color, 1 if scale < 0.7 else 2, cv2.LINE_AA)
