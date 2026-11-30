"""The main entry point: feed frames in, get perception and coaching events out."""
from __future__ import annotations

from typing import Callable, Iterator, Optional

import numpy as np

from .config import CoachConfig
from .messages import message_for
from .perception import (BlindSpotMonitor, HeadTracker, HoughLaneDetector, LeadTracker, MotionEstimator,
                         SignalReader, SignIdentifier, SignSpotter, YoloDetector)
from .report import TripReport
from .risk import DEFAULT_RULES, EventEngine, evaluate
from .types import Event, FrameResult, Perception


class Coach:
    """
    >>> coach = Coach()
    >>> for frame, t in frames:
    ...     result = coach.process(frame, t)
    ...     for event in result.started:
    ...         print(event.message)
    """

    def __init__(self, config: Optional[CoachConfig] = None, detector=None, lane_detector=None, rules=None):
        self.config = config or CoachConfig()
        c = self.config
        self.detector = detector or YoloDetector(c.model, c.detector_conf, c.image_size, c.device)
        self.lanes = lane_detector or HoughLaneDetector(smoothing=c.lane_smoothing)
        self.lead = LeadTracker(c.camera_hfov_deg, c.vehicle_height_m, c.corridor_width, c.ttc_history_s, c.hood_line)
        self.blind_spots = BlindSpotMonitor(self.detector, c.blind_spot_min_height)
        self.head: Optional[HeadTracker] = None  # created when a cabin camera frame first arrives
        self._move_start: dict[str, float] = {}
        self._checked_move: Optional[str] = None
        self.signals = SignalReader()
        self.sign_spotter = SignSpotter()
        try:
            self.sign_id = SignIdentifier(c.signs_dir)
        except Exception as e:  # never let sign naming stop a lesson; groups still work
            import sys
            print(f"sign names unavailable ({type(e).__name__}: {e})", file=sys.stderr)
            self.sign_id = SignIdentifier("")
        self.motion = MotionEstimator(c.hood_line, c.moving_threshold)
        self._stop_seen: Optional[float] = None    # when a close stop sign was first seen
        self._stop_last: float = 0.0               # when it was last seen
        self._stopped_since: Optional[float] = None
        self._stopped_at_sign = False
        self.rules = rules or DEFAULT_RULES
        self.engine = EventEngine(c)
        self._last_t = 0.0
        self._frames = 0

    def perceive(self, frame: np.ndarray, t: float, speed_kmh: Optional[float] = None,
                 extra: Optional[dict] = None) -> Perception:
        """`frame` is the road camera. `extra` holds the other cameras by role, e.g. {"left_rear": frame}."""
        h, w = frame.shape[:2]
        detections = self.detector.detect(frame)
        lanes = self.lanes.detect(frame)
        lead = self.lead.update(detections, lanes, (w, h), t, speed_kmh)
        blind = {}
        for side in ("left", "right"):
            f = (extra or {}).get(f"{side}_rear")
            if f is not None:
                blind[side] = self.blind_spots.occupied(f)
        gaze = unchecked = None
        cabin = (extra or {}).get("cabin")
        if cabin is not None:
            if self.head is None:
                c = self.config
                self.head = HeadTracker(c.pose_model, c.device, c.image_size, c.glance_threshold)
            gaze = self.head.update(cabin, t)
            unchecked = self._unchecked_move(lanes.offset, t)
        checked, self._checked_move = self._checked_move, None
        signals = self.signals.read(frame, detections)
        moving = self.motion.update(frame, t)
        if speed_kmh is not None:
            moving = speed_kmh > 3
        stop = self._stop_sign(signals.stop_sign_size, moving, t)
        return Perception(t=t, frame_size=(w, h), detections=detections, lanes=lanes, lead=lead,
                          speed_kmh=speed_kmh, blind_spot=blind, gaze=gaze, unchecked_move=unchecked,
                          signals=signals, moving=moving, stop_sign_run=stop == "ran", stop_sign_ok=stop == "ok",
                          checked_move=checked, signs=self._signs(frame))

    def _signs(self, frame: np.ndarray) -> list:
        out = self.sign_spotter.spot(frame)
        if self.sign_id.ready:
            for s in out:
                x1, y1, x2, y2 = (int(v) for v in s.box)
                try:
                    hit = self.sign_id.identify(frame[y1:y2, x1:x2], s.group)
                except Exception:
                    hit = None
                if hit:
                    s.code, s.score = hit
        return out

    def _stop_sign(self, size: float, moving: Optional[bool], t: float) -> Optional[str]:
        """Once per stop sign, as we leave it behind: "ran" without a full stop, "ok" after one."""
        c = self.config
        if moving is False:
            self._stopped_since = self._stopped_since if self._stopped_since is not None else t
        else:
            self._stopped_since = None
        if size >= c.stop_sign_close:
            if self._stop_seen is None:
                self._stop_seen, self._stopped_at_sign = t, False
            self._stop_last = t
        if self._stop_seen is not None and self._stopped_since is not None and t - self._stopped_since >= c.stop_min_s:
            self._stopped_at_sign = True
        if self._stop_seen is not None and size < c.stop_sign_close and t - self._stop_last > 0.5:
            if moving is not True:  # not under way yet, keep waiting
                return None
            self._stop_seen = None
            return "ok" if self._stopped_at_sign else "ran"
        return None

    def _unchecked_move(self, offset: Optional[float], t: float) -> Optional[str]:
        """Side of a move toward another lane with no glance to that side shortly before it started."""
        c = self.config
        side = None
        if offset is not None and abs(offset) >= c.lane_offset_warn:
            side = "right" if offset > 0 else "left"
        for s in list(self._move_start):
            if s != side:
                del self._move_start[s]
        if side is None:
            return None
        new = side not in self._move_start
        start = self._move_start.setdefault(side, t)
        checked = self.head.last_check[side] >= start - c.mirror_check_window_s
        if checked and new:
            self._checked_move = side
        return None if checked else side

    def process(self, frame: np.ndarray, t: float, speed_kmh: Optional[float] = None,
                extra: Optional[dict] = None) -> FrameResult:
        p = self.perceive(frame, t, speed_kmh, extra)
        conditions = evaluate(p, self.config, self.rules)
        active, started = self.engine.update(conditions, t)
        for e in started:
            e.message = message_for(e, self.config.language)
        self._last_t, self._frames = t, self._frames + 1
        return FrameResult(perception=p, active=active, started=started)

    def report(self) -> TripReport:
        self.engine.close(self._last_t)
        return TripReport(duration_s=self._last_t, events=list(self.engine.history), frames=self._frames,
                          language=self.config.language)


def read_video(path: str, stride: int = 1) -> Iterator[tuple[np.ndarray, float]]:
    """Yields (frame, seconds) from a video file."""
    import cv2

    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise FileNotFoundError(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    i = 0
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if i % stride == 0:
                yield frame, i / fps
            i += 1
    finally:
        cap.release()


def analyze_video(path: str, config: Optional[CoachConfig] = None, out_path: Optional[str] = None,
                  stride: int = 1, on_event: Optional[Callable[[Event], None]] = None) -> TripReport:
    """Runs the coach over a whole video. Optionally writes an annotated copy."""
    import cv2

    from .render import draw

    coach = Coach(config)
    writer = None
    fps = (cv2.VideoCapture(path).get(cv2.CAP_PROP_FPS) or 30.0) / stride
    for frame, t in read_video(path, stride):
        r = coach.process(frame, t)
        if on_event:
            for e in r.started:
                on_event(e)
        if out_path:
            if writer is None:
                h, w = frame.shape[:2]
                writer = cv2.VideoWriter(out_path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
            writer.write(draw(frame, r))
    if writer:
        writer.release()
        _to_h264(out_path)
    return coach.report()


def _to_h264(path: str) -> None:
    """OpenCV writes MPEG-4 Part 2, which many players (Windows included) will not open.
    Re-encode to H.264 with the ffmpeg bundled by imageio-ffmpeg. Keeps the original if that fails."""
    import os
    import subprocess

    try:
        import imageio_ffmpeg
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return
    tmp = path + ".h264.mp4"
    cmd = [ffmpeg, "-v", "error", "-y", "-i", path, "-c:v", "libx264", "-preset", "veryfast",
           "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", tmp]
    try:
        subprocess.run(cmd, check=True)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
