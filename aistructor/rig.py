"""Camera rig: reads every camera of the kit together, from files or live.

Simulation: one recorded video per camera, all started at the same moment.
Official: live cameras (USB index such as 0, or a stream URL such as rtsp://...).
The road camera drives the clock; the others are read alongside it.
"""
from __future__ import annotations

import time
from typing import Iterator, Optional, Union

import numpy as np

from .vehicle import ROLES

Source = Union[str, int]


def parse_source(s: str) -> Source:
    """'0' -> camera index 0, anything else stays a path or URL."""
    return int(s) if s.isdigit() else s


class CameraRig:
    def __init__(self, sources: dict[str, Source], live: bool = False):
        import cv2

        unknown = set(sources) - set(ROLES)
        if unknown:
            raise ValueError(f"unknown camera role(s): {', '.join(sorted(unknown))}; choose from {', '.join(ROLES)}")
        if "road" not in sources:
            raise ValueError("the road camera is required")
        self.live = live
        self.caps = {}
        for role, src in sources.items():
            cap = cv2.VideoCapture(src)
            if not cap.isOpened():
                self.release()
                raise FileNotFoundError(f"cannot open {role} camera: {src}")
            self.caps[role] = cap
        self.fps = self.caps["road"].get(cv2.CAP_PROP_FPS) or 30.0
        self._last = {}

    @property
    def duration_s(self) -> float:
        """Length of the road video in seconds (0 for live cameras)."""
        import cv2

        n = self.caps["road"].get(cv2.CAP_PROP_FRAME_COUNT) or 0
        return n / self.fps if n > 0 else 0.0

    @property
    def roles(self) -> list[str]:
        return list(self.caps)

    def frames(self, stride: int = 1) -> Iterator[tuple[float, dict[str, np.ndarray]]]:
        """Yields (seconds, {role: frame}). Ends when the road camera ends.
        A side camera that ends early or drops a frame repeats its last frame."""
        i, t0 = 0, time.monotonic()
        while True:
            frames: dict[str, Optional[np.ndarray]] = {}
            for role, cap in self.caps.items():
                if not self.live and i % stride != 0:
                    cap.grab()  # skip cheaply, keep cameras in step
                    continue
                ok, f = cap.read()
                if ok:
                    self._last[role] = f
                elif role == "road":
                    return
                frames[role] = self._last.get(role)
            if self.live or i % stride == 0:
                if frames.get("road") is None:
                    return
                t = time.monotonic() - t0 if self.live else i / self.fps
                yield t, {r: f for r, f in frames.items() if f is not None}
            i += 1

    def release(self) -> None:
        for cap in self.caps.values():
            cap.release()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.release()
