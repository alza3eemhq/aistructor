"""Tunable settings. Every threshold lives here so it can be adjusted and tested."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class CoachConfig:
    # Perception
    model: str = "yolo11n.pt"
    detector_conf: float = 0.35
    image_size: int = 640
    device: str = "cpu"
    camera_hfov_deg: float = 70.0  # road camera horizontal field of view
    vehicle_height_m: float = 1.5  # assumed real height of a car, for distance

    # Ego corridor when no lanes are found: central share of the frame width
    corridor_width: float = 0.30

    # Following distance (time gap) — needs own speed
    headway_warn_s: float = 2.0
    headway_danger_s: float = 1.0
    # Following distance without speed: distance to the lead car
    distance_warn_m: float = 12.0
    distance_danger_m: float = 6.0
    # Closing in fast
    ttc_warn_s: float = 3.0
    ttc_danger_s: float = 1.6
    ttc_history_s: float = 0.6  # window used to measure how fast the car ahead grows

    # Lane keeping
    lane_offset_warn: float = 0.55  # fraction of half lane width
    lane_offset_danger: float = 0.85  # on the line: losing lane control fails the test
    lane_smoothing: float = 0.75  # 0 = no smoothing, closer to 1 = smoother

    # Stopped behind a car: "see its tyres and a bit of the ground"
    hood_line: float = 1.0  # where our hood starts, as a share of frame height (1.0 = no hood in view)
    stop_gap_min: float = 0.05  # visible ground needed below the car ahead, share of frame height

    # Side cameras: a vehicle this tall (share of frame height) is in the blind spot
    blind_spot_min_height: float = 0.25

    # Cabin camera: a head turn this far past the driver's usual pose counts as a glance
    glance_threshold: float = 0.25
    # a move toward a side must follow a glance to that side within this many seconds
    mirror_check_window_s: float = 3.0
    pose_model: str = "yolo11n-pose.pt"

    # Traffic lights and stop signs: this big (share of frame height) means we are at the junction
    light_close: float = 0.06
    stop_sign_close: float = 0.08
    stop_min_s: float = 1.0  # a full stop at a stop sign lasts at least this long
    moving_threshold: float = 0.004  # road flow per second, share of frame width

    # Reference pictures of every sign, to tell the exact sign (local folder, see docs/signs.md)
    signs_dir: str = "data/signs"

    # Pedestrians
    pedestrian_min_height: float = 0.12  # share of frame height before we warn

    # Event engine
    min_duration_s: float = 0.4  # a condition must last this long to become an event
    end_grace_s: float = 0.5  # a gap shorter than this does not end an event
    cooldown_s: float = 4.0  # quiet time after an event before the same type speaks again

    language: str = "ar"  # "ar" or "en"
