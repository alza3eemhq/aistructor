"""Is our car moving? From the road camera alone, before the car's own speed (OBD-II) is connected.

Dense optical flow on a small grey copy of the road just above the hood: when
we move, the road surface streams past; when we stand, it does not, even if
other cars move around us.
"""
from __future__ import annotations

from collections import deque
from typing import Optional

import numpy as np


class MotionEstimator:
    def __init__(self, hood_line: float = 1.0, moving_threshold: float = 0.004, smooth_s: float = 0.6):
        self.hood_line = hood_line
        self.moving_threshold = moving_threshold  # flow per second as a share of frame width
        self.smooth_s = smooth_s
        self._prev: Optional[np.ndarray] = None
        self._prev_t: Optional[float] = None
        self._hist: deque = deque()
        self.flow: float = 0.0

    def update(self, frame: np.ndarray, t: float) -> Optional[bool]:
        """True moving, False stopped, None not known yet."""
        import cv2

        h, w = frame.shape[:2]
        y2 = int(h * min(self.hood_line, 1.0)) - 2
        y1 = int(h * 0.62)
        road = cv2.cvtColor(frame[y1:max(y2, y1 + 8), int(w * 0.2):int(w * 0.8)], cv2.COLOR_BGR2GRAY)
        small = cv2.resize(road, (160, max(16, int(160 * road.shape[0] / max(road.shape[1], 1)))))
        moving = None
        if self._prev is not None and self._prev.shape == small.shape and t > self._prev_t:
            f = cv2.calcOpticalFlowFarneback(self._prev, small, None, 0.5, 2, 15, 2, 5, 1.1, 0)
            per_s = float(np.median(np.linalg.norm(f, axis=2))) / 160 / (t - self._prev_t)
            self._hist.append((t, per_s))
            while self._hist and t - self._hist[0][0] > self.smooth_s:
                self._hist.popleft()
            self.flow = float(np.median([v for _, v in self._hist]))
            moving = self.flow > self.moving_threshold
        self._prev, self._prev_t = small, t
        return moving
