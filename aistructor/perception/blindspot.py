"""Blind spots from the rear-facing cameras under the side mirrors.

A vehicle that is large in the left-rear or right-rear camera is close beside
or just behind us: that side is occupied, and moving into it is unsafe.
"""
from __future__ import annotations

import numpy as np

from .detector import VEHICLES


class BlindSpotMonitor:
    def __init__(self, detector, min_height: float = 0.25):
        self.detector = detector
        self.min_height = min_height  # vehicle height as a share of the frame before the side counts as occupied

    def occupied(self, frame: np.ndarray) -> bool:
        h = frame.shape[0]
        for d in self.detector.detect_once(frame):
            if d.label in VEHICLES and d.height / h >= self.min_height:
                return True
        return False
