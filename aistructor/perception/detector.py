"""Road user detection and tracking (cars, trucks, buses, bikes, pedestrians)."""
from __future__ import annotations

from typing import Protocol

import numpy as np

from ..types import Detection

# COCO class ids we care about
ROAD_CLASSES = {0: "person", 1: "bicycle", 2: "car", 3: "motorcycle", 5: "bus", 7: "truck",
                9: "traffic light", 11: "stop sign"}
VEHICLES = {"car", "bus", "truck", "motorcycle"}


class Detector(Protocol):
    def detect(self, frame: np.ndarray) -> list[Detection]: ...


class YoloDetector:
    """Wraps an Ultralytics YOLO model with ByteTrack so detections keep an id across frames."""

    def __init__(self, model: str = "yolo11n.pt", conf: float = 0.35, image_size: int = 640, device: str = "cpu"):
        from ultralytics import YOLO  # imported here so the rest of the library works without it

        self.model = YOLO(model)
        self.conf = conf
        self.image_size = image_size
        self.device = device

    def detect_once(self, frame: np.ndarray) -> list[Detection]:
        """Detection without tracking, for extra cameras that must not share the road camera's track ids."""
        result = self.model.predict(frame, classes=list(ROAD_CLASSES), conf=self.conf, imgsz=self.image_size,
                                    device=self.device, verbose=False)[0]
        return self._to_detections(result)

    def detect(self, frame: np.ndarray) -> list[Detection]:
        result = self.model.track(
            frame,
            persist=True,
            tracker="bytetrack.yaml",
            classes=list(ROAD_CLASSES),
            conf=self.conf,
            imgsz=self.image_size,
            device=self.device,
            verbose=False,
        )[0]
        return self._to_detections(result)

    @staticmethod
    def _to_detections(result) -> list[Detection]:
        out: list[Detection] = []
        boxes = result.boxes
        if boxes is None or len(boxes) == 0:
            return out
        ids = boxes.id.int().tolist() if boxes.id is not None else [None] * len(boxes)
        for xyxy, cls, conf, tid in zip(boxes.xyxy.tolist(), boxes.cls.int().tolist(), boxes.conf.tolist(), ids):
            out.append(Detection(label=ROAD_CLASSES[cls], conf=float(conf), box=tuple(xyxy), track_id=tid))
        return out
