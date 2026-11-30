"""Core data types shared across the library."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Optional

Box = tuple[float, float, float, float]  # x1, y1, x2, y2 in pixels
Line = tuple[int, int, int, int]  # x1, y1, x2, y2 in pixels


class Severity(str, Enum):
    """WARN = needs practice. DANGER = a mistake that fails the road test."""
    INFO = "info"
    WARN = "warn"
    DANGER = "danger"

    @property
    def rank(self) -> int:
        return {"info": 0, "warn": 1, "danger": 2}[self.value]


class EventType(str, Enum):
    FOLLOWING_TOO_CLOSE = "following_too_close"
    COLLISION_RISK = "collision_risk"
    LANE_DEPARTURE = "lane_departure"
    PEDESTRIAN_AHEAD = "pedestrian_ahead"
    STOPPED_TOO_CLOSE = "stopped_too_close"
    UNSAFE_LANE_CHANGE = "unsafe_lane_change"
    NO_MIRROR_CHECK = "no_mirror_check"
    RED_LIGHT = "red_light"
    YELLOW_LIGHT = "yellow_light"
    STOP_SIGN = "stop_sign"
    SOLID_LINE = "solid_line"
    INSTRUCTION_NOT_FOLLOWED = "instruction_not_followed"


@dataclass
class Detection:
    label: str
    conf: float
    box: Box
    track_id: Optional[int] = None

    @property
    def height(self) -> float:
        return self.box[3] - self.box[1]

    @property
    def bottom_center(self) -> tuple[float, float]:
        return ((self.box[0] + self.box[2]) / 2, self.box[3])


@dataclass
class LaneEstimate:
    left: Optional[Line] = None
    right: Optional[Line] = None
    # Signed offset of the camera from the lane centre, as a fraction of
    # half the lane width: 0 = centred, -1 = on the left line, +1 = on the right.
    offset: Optional[float] = None
    # Solid line (crossing it is prohibited) or dashed; None when unknown.
    left_solid: Optional[bool] = None
    right_solid: Optional[bool] = None

    @property
    def found(self) -> bool:
        return self.left is not None and self.right is not None


@dataclass
class LeadVehicle:
    detection: Detection
    distance_m: float
    ttc_s: Optional[float] = None  # time to collision, None when not closing in
    headway_s: Optional[float] = None  # only when own speed is known
    # Visible road between the car's rear tyres and our hood, as a share of
    # frame height. Instructor's rule when stopped: you must see its tyres
    # and a bit of the ground.
    ground_gap: Optional[float] = None


@dataclass
class SignalState:
    """Traffic control ahead. Sizes are the object's height as a share of the frame (bigger = closer)."""
    light: Optional[str] = None  # "red", "yellow", "green"
    light_size: float = 0.0
    stop_sign_size: float = 0.0


@dataclass
class Perception:
    t: float
    frame_size: tuple[int, int]  # width, height
    detections: list[Detection] = field(default_factory=list)
    lanes: LaneEstimate = field(default_factory=LaneEstimate)
    lead: Optional[LeadVehicle] = None
    speed_kmh: Optional[float] = None
    # From the side cameras: {"left": True} means a vehicle is in the left blind spot.
    # Empty when the car has no side cameras.
    blind_spot: dict = field(default_factory=dict)
    # From the cabin camera: where the driver looks now ("left", "right", "forward")
    # and the side of a move into another lane that had no mirror and shoulder check.
    gaze: Optional[str] = None
    unchecked_move: Optional[str] = None
    signals: SignalState = field(default_factory=SignalState)
    moving: Optional[bool] = None  # from the road camera until OBD-II speed is connected
    stop_sign_run: bool = False  # passed a stop sign without stopping
    stop_sign_ok: bool = False  # passed a stop sign after a full stop
    checked_move: Optional[str] = None  # side of a move that started with a proper mirror and shoulder check
    signs: list = field(default_factory=list)  # SignSighting: group of each road sign ahead


@dataclass
class Condition:
    """A risky state seen in one frame, before debouncing."""
    type: EventType
    severity: Severity
    detail: dict = field(default_factory=dict)


@dataclass
class Event:
    type: EventType
    severity: Severity
    t_start: float
    t_end: Optional[float] = None
    detail: dict = field(default_factory=dict)
    message: str = ""

    @property
    def duration(self) -> float:
        return 0.0 if self.t_end is None else self.t_end - self.t_start

    def to_dict(self) -> dict:
        d = asdict(self)
        d["type"] = self.type.value
        d["severity"] = self.severity.value
        return d


@dataclass
class FrameResult:
    perception: Perception
    active: list[Event] = field(default_factory=list)
    started: list[Event] = field(default_factory=list)
