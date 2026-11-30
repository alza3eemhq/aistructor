"""Lane line detection with classic computer vision (colour mask + edges + Hough lines).

Fast and dependency-light; good enough on marked roads in daylight. The interface
is small so a learned lane model can replace it later.
"""
from __future__ import annotations

from typing import Optional

import cv2
import numpy as np

from ..types import LaneEstimate, Line


class HoughLaneDetector:
    def __init__(self, smoothing: float = 0.75, roi_top: float = 0.62):
        self.smoothing = smoothing
        self.roi_top = roi_top  # lanes are searched below this share of the frame height
        self._left: Optional[np.ndarray] = None  # smoothed (slope, intercept)
        self._right: Optional[np.ndarray] = None
        self._miss = {"left": 0, "right": 0}
        # how much of each line is painted, smoothed over frames: ~1 solid, well below dashed
        self._paint = {"left": None, "right": None}
        self._colour_mask: Optional[np.ndarray] = None

    def _mask(self, frame: np.ndarray) -> np.ndarray:
        hls = cv2.cvtColor(frame, cv2.COLOR_BGR2HLS)
        white = cv2.inRange(hls, (0, 190, 0), (180, 255, 255))
        yellow = cv2.inRange(hls, (12, 70, 90), (40, 210, 255))
        mask = cv2.bitwise_or(white, yellow)
        self._colour_mask = mask
        gray = cv2.GaussianBlur(cv2.bitwise_and(frame, frame, mask=mask), (5, 5), 0)
        edges = cv2.Canny(cv2.cvtColor(gray, cv2.COLOR_BGR2GRAY), 50, 150)
        h, w = edges.shape
        roi = np.zeros_like(edges)
        poly = np.array([[(int(0.05 * w), h), (int(0.45 * w), int(self.roi_top * h)),
                          (int(0.55 * w), int(self.roi_top * h)), (int(0.95 * w), h)]], dtype=np.int32)
        cv2.fillPoly(roi, poly, 255)
        return cv2.bitwise_and(edges, roi)

    def _fit(self, segments, side: str, w: int) -> Optional[np.ndarray]:
        pts = []
        for x1, y1, x2, y2 in segments:
            if x2 == x1:
                continue
            slope = (y2 - y1) / (x2 - x1)
            if abs(slope) < 0.4 or abs(slope) > 3:
                continue
            if side == "left" and slope < 0 and max(x1, x2) < 0.55 * w:
                pts.append((slope, y1 - slope * x1, np.hypot(x2 - x1, y2 - y1)))
            if side == "right" and slope > 0 and min(x1, x2) > 0.45 * w:
                pts.append((slope, y1 - slope * x1, np.hypot(x2 - x1, y2 - y1)))
        if not pts:
            return None
        arr = np.array(pts)
        return np.average(arr[:, :2], axis=0, weights=arr[:, 2])

    def _smooth(self, side: str, new: Optional[np.ndarray]) -> Optional[np.ndarray]:
        prev = getattr(self, f"_{side}")
        if new is None:
            self._miss[side] += 1
            if self._miss[side] > 8:  # forget a line after ~8 frames without it
                setattr(self, f"_{side}", None)
            return getattr(self, f"_{side}")
        self._miss[side] = 0
        val = new if prev is None else self.smoothing * prev + (1 - self.smoothing) * new
        setattr(self, f"_{side}", val)
        return val

    def detect(self, frame: np.ndarray) -> LaneEstimate:
        h, w = frame.shape[:2]
        segs = cv2.HoughLinesP(self._mask(frame), 1, np.pi / 180, 20, minLineLength=20, maxLineGap=100)
        segs = [] if segs is None else segs.reshape(-1, 4).tolist()
        left = self._smooth("left", self._fit(segs, "left", w))
        right = self._smooth("right", self._fit(segs, "right", w))

        y_bot, y_top = h, int(self.roi_top * h)

        def to_line(p) -> Optional[Line]:
            if p is None:
                return None
            m, b = p
            return (int((y_bot - b) / m), y_bot, int((y_top - b) / m), y_top)

        est = LaneEstimate(left=to_line(left), right=to_line(right))
        est.left_solid = self._solid("left", est.left, h)
        est.right_solid = self._solid("right", est.right, h)
        if est.found:
            xl, xr = est.left[0], est.right[0]
            half = (xr - xl) / 2
            if half > 0.1 * w:  # ignore implausibly narrow lanes
                est.offset = float((w / 2 - (xl + xr) / 2) / half)
        return est

    def _solid(self, side: str, line: Optional[Line], h: int) -> Optional[bool]:
        """Solid (no crossing, the "prohibition line") or dashed, from how much of the line is painted."""
        if line is None or self._colour_mask is None:
            self._paint[side] = None
            return None
        mask = cv2.dilate(self._colour_mask, np.ones((5, 9), np.uint8))
        x1, y1, x2, y2 = line
        ys = np.linspace(y2 + 4, y1 - 6, 40)
        xs = x1 + (ys - y1) * (x2 - x1) / (y2 - y1 if y2 != y1 else 1)
        mw = mask.shape[1]
        hits = [mask[int(y), int(x)] > 0 for x, y in zip(xs, ys) if 0 <= int(x) < mw and 0 <= int(y) < mask.shape[0]]
        if len(hits) < 10:
            return None
        cover = float(np.mean(hits))
        prev = self._paint[side]
        self._paint[side] = cover if prev is None else 0.8 * prev + 0.2 * cover
        return self._paint[side] >= 0.75
