"""Vehicle profiles: where the kit's cameras sit on a given car.

The kit is built first for the car used in the Abu Dhabi road test, and is
meant to fit other cars too. Each car gets a profile; the rest of the
library reads its numbers from here, so a new car is a new profile, not new code.

Numbers marked measured=False are starting values. They must be measured on
the real car (camera height, field of view, where the hood starts in the frame)
before results from that car are trusted.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Optional

from .config import CoachConfig


# Every camera position the kit knows about.
ROLES = ("road", "cabin", "rear", "left_front", "left_rear", "right_front", "right_rear")

ROLE_NAMES = {
    "road": "Road, at the rear-view mirror facing forward",
    "cabin": "Cabin, at the rear-view mirror facing the driver",
    "rear": "Rear of the car",
    "left_front": "Under the left mirror, facing forward",
    "left_rear": "Under the left mirror, facing back (left blind spot)",
    "right_front": "Under the right mirror, facing forward",
    "right_rear": "Under the right mirror, facing back (right blind spot)",
}


@dataclass(frozen=True)
class CameraMount:
    role: str  # one of ROLES
    hfov_deg: float = 70.0  # horizontal field of view
    height_m: Optional[float] = None  # mounting height above the road
    hood_line: float = 1.0  # where the hood starts, share of frame height (1.0 = not in view)


@dataclass(frozen=True)
class VehicleProfile:
    key: str
    name: str
    cameras: tuple[CameraMount, ...] = field(default_factory=tuple)
    # Signals the kit reads from the car (OBD-II / CAN). Speed is standard on OBD-II;
    # the others depend on the car and must be confirmed on it.
    signals: tuple[str, ...] = ("speed",)
    measured: bool = False

    def camera(self, role: str) -> Optional[CameraMount]:
        return next((c for c in self.cameras if c.role == role), None)

    def apply(self, config: CoachConfig) -> CoachConfig:
        """Return a copy of the config with this car's road-camera numbers."""
        road = self.camera("road")
        if road is None:
            return config
        return replace(config, camera_hfov_deg=road.hfov_deg, hood_line=road.hood_line)


GENERIC = VehicleProfile(
    key="generic",
    name="Any car, road camera behind the rear-view mirror",
    cameras=(CameraMount("road"),),
)

COROLLA_2026 = VehicleProfile(
    key="corolla_2026",
    name="Toyota Corolla 2026 (current Abu Dhabi road test car)",
    cameras=tuple(CameraMount(r) for r in ROLES),  # 7 cameras, see ROLE_NAMES
    signals=("speed", "brake", "indicators"),  # brake and indicators: to confirm on the car
    measured=False,
)

PROFILES: dict[str, VehicleProfile] = {p.key: p for p in (GENERIC, COROLLA_2026)}


def get_profile(key: str) -> VehicleProfile:
    try:
        return PROFILES[key]
    except KeyError:
        raise ValueError(f"unknown vehicle '{key}', choose from: {', '.join(PROFILES)}") from None
