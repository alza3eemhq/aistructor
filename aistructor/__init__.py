"""AIstructor — an AI driving instructor that watches the road and speaks up."""
from .coach import Coach, analyze_video, read_video
from .config import CoachConfig
from .report import TripReport
from .types import Event, EventType, FrameResult, Perception, Severity

__all__ = ["Coach", "CoachConfig", "analyze_video", "read_video", "TripReport",
           "Event", "EventType", "FrameResult", "Perception", "Severity"]
__version__ = "0.1.0"

from .vehicle import PROFILES, VehicleProfile, CameraMount, get_profile  # noqa: E402
