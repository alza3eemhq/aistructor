"""Spot road signs by shape and colour, to know which group of sign is ahead.

UAE signs follow fixed shapes and colours: a red triangle pointing up warns,
pointing down means give way, a red ring forbids, a blue disc commands, a red
octagon is stop. Signs stand on the right of the road, above the traffic, so
only that part of the frame is searched. Warning and prohibition signs have a
white face inside the red border; a car's red tail light does not, which keeps
tail lights out.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np


@dataclass
class SignSighting:
    group: str  # "warning", "give_way", "prohibition", "mandatory", "stop"
    box: tuple
    size: float  # height as a share of frame height
    code: Optional[int] = None  # the exact sign's number, when it could be told
    score: float = 0.0


def _white_inside(hsv, cnt, shrink: float = 0.45) -> bool:
    import cv2

    x, y, w, h = cv2.boundingRect(cnt)
    cx, cy = x + w / 2, y + h / 2
    x1, x2 = int(cx - w * shrink / 2), int(cx + w * shrink / 2)
    y1, y2 = int(cy - h * shrink / 2), int(cy + h * shrink / 2)
    inner = hsv[max(y1, 0):y2, max(x1, 0):x2]
    if inner.size == 0:
        return False
    s, v = inner[..., 1], inner[..., 2]
    return float(np.mean((s < 70) & (v > 140))) > 0.3


def _octagon(cnt) -> bool:
    """A stop sign's eight corners survive a fine polygon fit; a circle breaks into more sides."""
    import cv2

    hull = cv2.convexHull(cnt)
    n = len(cv2.approxPolyDP(hull, 0.01 * cv2.arcLength(hull, True), True))
    return 7 <= n <= 9


def _red_inside(red_mask, cnt, shrink: float = 0.5) -> bool:
    """A stop sign is red right through; a red ring around blue or white is not."""
    import cv2

    x, y, w, h = cv2.boundingRect(cnt)
    cx, cy = x + w / 2, y + h / 2
    inner = red_mask[int(cy - h * shrink / 2):int(cy + h * shrink / 2), int(cx - w * shrink / 2):int(cx + w * shrink / 2)]
    return inner.size > 0 and float(np.mean(inner > 0)) > 0.35


class SignSpotter:
    def __init__(self, min_px: int = 14, max_share: float = 0.25):
        self.min_px = min_px
        self.max_share = max_share

    def spot(self, frame: np.ndarray) -> list[SignSighting]:
        import cv2

        H, W = frame.shape[:2]
        x0, y1 = int(W * 0.45), int(H * 0.72)
        roi = frame[:y1, x0:]
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        red = cv2.inRange(hsv, (0, 100, 70), (10, 255, 255)) | cv2.inRange(hsv, (165, 100, 70), (180, 255, 255))
        blue = cv2.inRange(hsv, (100, 140, 60), (125, 255, 255))
        out = []
        for mask, colour in ((red, "red"), (blue, "blue")):
            mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
            cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for c in cnts:
                x, y, w, h = cv2.boundingRect(c)
                if min(w, h) < self.min_px or h > self.max_share * H or not 0.6 < w / h < 1.5:
                    continue
                area = cv2.contourArea(c)
                peri = cv2.arcLength(c, True)
                if peri == 0:
                    continue
                circ = 4 * np.pi * cv2.contourArea(cv2.convexHull(c)) / peri ** 2
                approx = cv2.approxPolyDP(c, 0.04 * peri, True)
                group = None
                if colour == "red":
                    if len(approx) == 3 and _white_inside(hsv, c):
                        top = min(p[0][1] for p in approx)
                        pointed_up = sum(1 for p in approx if p[0][1] - top < 0.2 * h) == 1
                        group = "warning" if pointed_up else "give_way"
                    elif _octagon(c) and area / (w * h) > 0.6 and _red_inside(red, c):
                        group = "stop"
                    elif circ > 0.75 and _white_inside(hsv, c):
                        group = "prohibition"
                elif circ > 0.8 and area / (w * h) > 0.6:
                    group = "mandatory"
                if group:
                    out.append(SignSighting(group, (x + x0, y, x + x0 + w, y + h), round(h / H, 3)))
        return out
