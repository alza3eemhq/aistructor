"""Where the driver is looking, from the cabin camera at the rear-view mirror.

A YOLO pose model finds the face keypoints (nose, eyes, ears). How far the
nose sits from the middle of the ears gives the head's left/right turn (yaw).
The driver's usual pose (looking at the road) is learned as a running median,
so the camera does not have to face the driver straight on. A turn well past
that baseline is a glance to that side: mirror or shoulder check.

The camera faces the driver, so the driver's right is the image's left.
"""
from __future__ import annotations

from collections import deque
from statistics import median
from typing import Optional

import numpy as np

NOSE, L_EYE, R_EYE, L_EAR, R_EAR = 0, 1, 2, 3, 4


def head_yaw(kp: np.ndarray, min_conf: float = 0.4) -> Optional[float]:
    """Head turn toward the driver's right, roughly -1..1, from 17x3 COCO keypoints (x, y, conf).
    None when the face is not visible enough."""
    def ok(i):
        return kp[i, 2] >= min_conf

    if not ok(NOSE):
        return None
    nose_x = kp[NOSE, 0]
    if ok(L_EAR) and ok(R_EAR):
        a, b = kp[L_EAR, 0], kp[R_EAR, 0]
    elif ok(L_EYE) and ok(R_EYE):
        a, b = kp[L_EYE, 0], kp[R_EYE, 0]
    elif ok(L_EAR) or ok(R_EAR):
        # one ear hidden: the head is turned well away from that ear.
        # driver's left ear (L_EAR) hidden means the head turned to the driver's left.
        return 1.0 if ok(L_EAR) else -1.0
    else:
        return None
    width = abs(a - b)
    if width < 1:
        return None
    # image x grows toward the driver's left, so a nose moving to larger x is a turn to the driver's left
    return float(-(nose_x - (a + b) / 2) / width)


class HeadTracker:
    def __init__(self, model: str = "yolo11n-pose.pt", device: str = "cpu", image_size: int = 640,
                 glance_threshold: float = 0.25, baseline_s: float = 10.0, merge_s: float = 0.6):
        from ultralytics import YOLO

        self.model = YOLO(model)
        self.device = device
        self.image_size = image_size
        self.glance_threshold = glance_threshold
        self.baseline_s = baseline_s
        self.merge_s = merge_s  # a second glance to the same side this soon after the last one is the same glance
        self.glances: list[tuple[str, float]] = []  # (side, start time), one entry per real glance
        self._yaws: deque = deque()
        self.last_check: dict[str, float] = {"left": float("-inf"), "right": float("-inf")}
        self.gaze: Optional[str] = None
        self.yaw: Optional[float] = None
        self.keypoints: Optional[np.ndarray] = None

    def keypoints_of_driver(self, frame: np.ndarray) -> Optional[np.ndarray]:
        r = self.model.predict(frame, imgsz=self.image_size, device=self.device, verbose=False)[0]
        if r.keypoints is None or len(r.keypoints) == 0:
            return None
        boxes = r.boxes.xyxy.cpu().numpy()
        biggest = int(np.argmax((boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1])))  # nearest person
        return r.keypoints.data[biggest].cpu().numpy()

    def update(self, frame: np.ndarray, t: float) -> Optional[str]:
        self.keypoints = self.keypoints_of_driver(frame)
        return self.update_from_keypoints(self.keypoints, t)

    def update_from_keypoints(self, kp: Optional[np.ndarray], t: float) -> Optional[str]:
        yaw = None if kp is None else head_yaw(kp)
        self.yaw = yaw
        if yaw is None:
            self.gaze = None
            return None
        self._yaws.append((t, yaw))
        while self._yaws and t - self._yaws[0][0] > self.baseline_s:
            self._yaws.popleft()
        base = median(y for _, y in self._yaws)
        delta = yaw - base
        # hysteresis: entering a side needs the full threshold, leaving it needs the head back past 60%,
        # so a head resting near the edge does not flicker in and out
        enter, leave = self.glance_threshold, self.glance_threshold * 0.6
        prev = self.gaze if self.gaze in ("left", "right") else None
        if prev == "right" and delta >= leave or delta >= enter:
            gaze = "right"
        elif prev == "left" and delta <= -leave or delta <= -enter:
            gaze = "left"
        else:
            gaze = "forward"
        if gaze in self.last_check:
            if gaze != prev:
                last_same = next((s for s in reversed(self.glances) if s[0] == gaze), None)
                if last_same is None or t - self.last_check[gaze] > self.merge_s:
                    self.glances.append((gaze, t))
            self.last_check[gaze] = t
        self.gaze = gaze
        return gaze
