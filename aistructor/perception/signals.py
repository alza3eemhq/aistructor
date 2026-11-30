"""Traffic lights and stop signs ahead.

YOLO already finds "traffic light" and "stop sign" (COCO classes). The light's
colour comes from the lit lamp: the crop is split into top, middle and bottom
thirds (UAE lights are vertical: red, amber, green) and the brightest,
most saturated third wins, checked against the hue it should have.
"""
from __future__ import annotations

from typing import Optional

import numpy as np

from ..types import Detection, SignalState


def light_colour(frame: np.ndarray, box: tuple) -> Optional[str]:
    import cv2

    x1, y1, x2, y2 = (int(v) for v in box)
    crop = frame[max(y1, 0):max(y2, 0), max(x1, 0):max(x2, 0)]
    if crop.size == 0 or crop.shape[0] < 9:
        return None
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[..., 0].astype(int), hsv[..., 1].astype(int), hsv[..., 2].astype(int)
    lit = (s > 90) & (v > 150)
    hue_ok = {
        "red": (h <= 10) | (h >= 160),
        "yellow": (h >= 11) & (h <= 35),
        "green": (h >= 40) & (h <= 95),
    }
    thirds = {"red": slice(0, crop.shape[0] // 3), "yellow": slice(crop.shape[0] // 3, 2 * crop.shape[0] // 3),
              "green": slice(2 * crop.shape[0] // 3, crop.shape[0])}
    score = {}
    for colour, rows in thirds.items():
        mask = lit[rows] & hue_ok[colour][rows]
        score[colour] = mask.mean() if mask.size else 0.0
    best = max(score, key=score.get)
    return best if score[best] > 0.02 else None


class SignalReader:
    def __init__(self, light_min_height: float = 0.03, stop_min_height: float = 0.05):
        self.light_min_height = light_min_height  # lights smaller than this share of frame height are too far
        self.stop_min_height = stop_min_height

    def read(self, frame: np.ndarray, detections: list[Detection]) -> SignalState:
        h, w = frame.shape[:2]
        light, light_h, stop_h = None, 0.0, 0.0
        for d in detections:
            rel_h = d.height / h
            cx = (d.box[0] + d.box[2]) / 2
            if d.label == "traffic light" and rel_h >= self.light_min_height and 0.15 * w < cx < 0.85 * w:
                if rel_h > light_h:  # the biggest light ahead is the one that applies to us
                    colour = light_colour(frame, d.box)
                    if colour:
                        light, light_h = colour, rel_h
            elif d.label == "stop sign" and rel_h >= self.stop_min_height:
                stop_h = max(stop_h, rel_h)
        return SignalState(light=light, light_size=round(light_h, 3), stop_sign_size=round(stop_h, 3))
