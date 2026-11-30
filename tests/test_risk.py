from aistructor.config import CoachConfig
from aistructor.perception.lead import LeadTracker, focal_px
from aistructor.risk import EventEngine, evaluate
from aistructor.types import (Condition, Detection, EventType, LaneEstimate, LeadVehicle,
                              Perception, Severity)

C = CoachConfig()
W, H = 1280, 720


def perception(lead=None, offset=None, detections=None, speed=None):
    lanes = LaneEstimate(offset=offset)
    return Perception(t=0, frame_size=(W, H), detections=detections or [], lanes=lanes, lead=lead, speed_kmh=speed)


def car(h=100, x=W / 2, tid=1):
    return Detection("car", 0.9, (x - h, H - 100 - h, x + h, H - 100), tid)


def test_distance_rule_without_speed():
    near = LeadVehicle(car(), distance_m=5)
    far = LeadVehicle(car(), distance_m=30)
    assert evaluate(perception(near), C)[0].severity == Severity.DANGER
    assert evaluate(perception(far), C) == []


def test_headway_rule_with_speed_wins_over_distance():
    lead = LeadVehicle(car(), distance_m=30, headway_s=0.8)
    cond = evaluate(perception(lead, speed=120), C)
    assert cond[0].type == EventType.FOLLOWING_TOO_CLOSE and cond[0].severity == Severity.DANGER


def test_collision_risk_replaces_following_too_close():
    lead = LeadVehicle(car(), distance_m=5, ttc_s=1.0)
    types = [c.type for c in evaluate(perception(lead), C)]
    assert types == [EventType.COLLISION_RISK]


def test_lane_departure_side():
    cond = evaluate(perception(offset=-0.8), C)
    assert cond[0].type == EventType.LANE_DEPARTURE and cond[0].detail["side"] == "left"
    assert evaluate(perception(offset=0.2), C) == []


def test_pedestrian_in_path():
    person = Detection("person", 0.8, (W / 2 - 20, 400, W / 2 + 20, 600))
    assert evaluate(perception(detections=[person]), C)[0].type == EventType.PEDESTRIAN_AHEAD


def test_ttc_from_growing_box():
    lt = LeadTracker()
    lanes = LaneEstimate()
    ttc = None
    for i in range(20):  # car image grows 10 px every 0.1 s
        t, h = i * 0.1, 100 + i * 10
        lead = lt.update([car(h)], lanes, (W, H), t)
        ttc = lead.ttc_s
    # at the last frame h=290 grows at 100 px/s  ->  TTC ≈ 2.9 s
    assert ttc is not None and 2.5 < ttc < 3.3


def test_distance_pinhole():
    f = focal_px(W, 70)
    lt = LeadTracker()
    lead = lt.update([car(h=100)], LaneEstimate(), (W, H), 0)
    assert abs(lead.distance_m - f * 1.5 / 100) < 0.1  # box height is h


def cond(sev=Severity.WARN):
    return [Condition(EventType.LANE_DEPARTURE, sev)]


def test_engine_debounce_and_cooldown():
    e = EventEngine(C)
    assert e.update(cond(), 0.0)[1] == []          # too short yet
    _, started = e.update(cond(), 0.5)
    assert len(started) == 1                        # lasted 0.5 s >= 0.4 s
    assert e.update(cond(), 0.6)[1] == []           # same event, not repeated
    e.update([], 0.7)                               # short gap keeps it open
    assert e.update(cond(), 0.8)[1] == []
    e.update([], 2.0)                               # gap > grace: event ends
    assert e.history[0].t_end == 0.8
    e.update(cond(), 3.0); _, s2 = e.update(cond(), 3.6)
    assert s2 == []                                 # inside cooldown (0.8 + 4 s)
    e.update([], 5.0)
    e.update(cond(), 6.0); _, s3 = e.update(cond(), 6.5)
    assert len(s3) == 1                             # after cooldown it speaks again


def test_engine_escalates_severity():
    e = EventEngine(C)
    e.update(cond(Severity.WARN), 0.0)
    _, started = e.update(cond(Severity.WARN), 0.5)
    e.update(cond(Severity.DANGER), 0.6)
    assert started[0].severity == Severity.DANGER


def test_stopped_too_close_needs_ground_below_tyres():
    close = LeadVehicle(car(), distance_m=3, ground_gap=0.02)
    ok = LeadVehicle(car(), distance_m=5, ground_gap=0.10)
    types = [x.type for x in evaluate(perception(close), C)]
    assert types == [EventType.STOPPED_TOO_CLOSE]  # replaces following_too_close
    assert EventType.STOPPED_TOO_CLOSE not in [x.type for x in evaluate(perception(ok), C)]
    # moving or still closing in: other rules handle it
    assert EventType.STOPPED_TOO_CLOSE not in [x.type for x in evaluate(perception(close, speed=40), C)]


def test_lane_on_the_line_fails():
    assert evaluate(perception(offset=0.6), C)[0].severity == Severity.WARN
    assert evaluate(perception(offset=0.9), C)[0].severity == Severity.DANGER


def test_report_is_pass_or_fail():
    from aistructor.report import TripReport
    from aistructor.types import Event
    warn = Event(EventType.LANE_DEPARTURE, Severity.WARN, 1.0, 2.0)
    fail = Event(EventType.COLLISION_RISK, Severity.DANGER, 5.0, 6.0)
    assert TripReport(60, [warn]).ready
    r = TripReport(60, [warn, fail], language="ar")
    assert not r.ready and r.verdict == "هذه الحصة: راسب"
    d = r.to_dict()
    assert len(d["fails"]) == 1 and len(d["practice"]) == 1 and "score" not in d


def test_vehicle_profiles():
    from aistructor.vehicle import get_profile
    car = get_profile("corolla_2026")
    assert car.camera("road") and car.camera("cabin") and len(car.cameras) == 7
    cfg = car.apply(CoachConfig(language="en"))
    assert cfg.language == "en" and cfg.camera_hfov_deg == car.camera("road").hfov_deg
    import pytest
    with pytest.raises(ValueError):
        get_profile("tesla")


def test_unsafe_lane_change_needs_a_car_in_that_blind_spot():
    p = perception(offset=0.7)
    p.blind_spot = {"right": True, "left": False}
    cond = evaluate(p, C)
    assert [x.type for x in cond] == [EventType.UNSAFE_LANE_CHANGE] and cond[0].severity == Severity.DANGER
    p.blind_spot = {"right": False}
    assert [x.type for x in evaluate(p, C)] == [EventType.LANE_DEPARTURE]


def test_rig_requires_road_and_known_roles():
    import pytest
    from aistructor.rig import CameraRig, parse_source
    assert parse_source("0") == 0 and parse_source("rtsp://x") == "rtsp://x"
    with pytest.raises(ValueError):
        CameraRig({"cabin": "x.mp4"})
    with pytest.raises(ValueError):
        CameraRig({"road": "x.mp4", "roof": "y.mp4"})


def test_compose_adds_tiles_without_resizing_road():
    import numpy as np
    from aistructor.session import compose
    road = np.zeros((720, 1280, 3), np.uint8)
    out = compose(road, {"rear": np.full((480, 640, 3), 255, np.uint8)})
    assert out.shape == road.shape and out[20, 1200].sum() > 0


def _face(nose_x, l_ear_x=360, r_ear_x=280, ears=(1, 1)):
    import numpy as np
    kp = np.zeros((17, 3))
    kp[0] = (nose_x, 200, 0.9)                       # nose
    kp[1], kp[2] = (335, 190, 0.9), (305, 190, 0.9)  # eyes
    kp[3] = (l_ear_x, 200, 0.9 * ears[0])            # driver's left ear: image right
    kp[4] = (r_ear_x, 200, 0.9 * ears[1])            # driver's right ear: image left
    return kp


def test_head_yaw_direction():
    from aistructor.perception.cabin import head_yaw
    assert abs(head_yaw(_face(320))) < 0.01            # facing the camera
    assert head_yaw(_face(290)) > 0.3                  # nose toward image left = driver's right
    assert head_yaw(_face(350)) < -0.3                 # driver's left
    assert head_yaw(_face(300, ears=(1, 0))) > 0.3     # right ear hidden behind the head: turned right


def test_glance_against_learned_baseline():
    from aistructor.perception.cabin import HeadTracker
    h = HeadTracker.__new__(HeadTracker)  # no model needed for the logic
    from collections import deque
    h.glance_threshold, h.baseline_s, h._yaws, h.merge_s, h.glances, h.gaze = 0.25, 10.0, deque(), 0.6, [], None
    h.last_check = {"left": float("-inf"), "right": float("-inf")}
    for i in range(30):  # driver looks at the road with the head a little to the left of the camera
        assert h.update_from_keypoints(_face(330), i * 0.1) == "forward"
    assert h.update_from_keypoints(_face(295), 3.1) == "right"
    assert h.last_check["right"] == 3.1


def test_move_without_glance_fails_and_with_glance_passes():
    from aistructor.coach import Coach
    from aistructor.perception.cabin import HeadTracker
    from collections import deque
    coach = Coach.__new__(Coach)
    coach.config, coach._move_start, coach._checked_move = C, {}, None
    coach.head = HeadTracker.__new__(HeadTracker)
    coach.head.last_check = {"left": float("-inf"), "right": float("-inf")}
    assert coach._unchecked_move(0.1, 1.0) is None
    assert coach._unchecked_move(0.7, 2.0) == "right"      # moved right, never looked right
    coach._unchecked_move(0.0, 3.0)                        # back in lane
    coach.head.last_check["right"] = 9.0                   # looked right
    assert coach._unchecked_move(0.7, 10.5) is None        # moved within 3 s of the glance
    assert coach._checked_move == "right"                  # and that is worth praise
    p = perception(offset=0.7)
    p.unchecked_move = "left"
    assert [x.type for x in evaluate(p, C)] == [EventType.NO_MIRROR_CHECK]


def test_flickering_glance_counts_once():
    from collections import deque
    from aistructor.perception.cabin import HeadTracker
    h = HeadTracker.__new__(HeadTracker)
    h.glance_threshold, h.baseline_s, h._yaws, h.merge_s, h.glances, h.gaze = 0.25, 10.0, deque(), 0.6, [], None
    h.last_check = {"left": float("-inf"), "right": float("-inf")}
    t = 0.0
    for _ in range(30):
        h.update_from_keypoints(_face(330), t); t += 0.1
    for nose in (295, 312, 295, 312, 295):  # head wobbling right at the edge, then back past it
        h.update_from_keypoints(_face(nose), t); t += 0.1
    for _ in range(10):
        h.update_from_keypoints(_face(330), t); t += 0.1
    h.update_from_keypoints(_face(295), t)  # a real second glance, well after the first
    assert [g for g, _ in h.glances] == ["right", "right"]


def _light(lit):
    import numpy as np
    img = np.zeros((90, 30, 3), np.uint8)
    rows = {"red": (5, 25), "yellow": (35, 55), "green": (65, 85)}[lit]
    colour = {"red": (0, 0, 255), "yellow": (0, 200, 255), "green": (80, 255, 0)}[lit]
    img[rows[0]:rows[1], 5:25] = colour
    return img


def test_light_colour_from_lit_lamp():
    from aistructor.perception.signals import light_colour
    for c in ("red", "yellow", "green"):
        assert light_colour(_light(c), (0, 0, 30, 90)) == c
    import numpy as np
    assert light_colour(np.zeros((90, 30, 3), np.uint8), (0, 0, 30, 90)) is None


def test_red_and_amber_rules_need_us_moving_and_close():
    from aistructor.types import SignalState
    p = perception()
    p.signals, p.moving = SignalState("red", 0.1), True
    assert [x.type for x in evaluate(p, C)] == [EventType.RED_LIGHT]
    p.moving = False
    assert evaluate(p, C) == []
    p.signals, p.moving = SignalState("yellow", 0.1), True
    assert evaluate(p, C)[0].severity == Severity.WARN
    p.signals = SignalState("red", 0.02)  # far away
    assert evaluate(p, C) == []


def test_stop_sign_needs_a_full_stop():
    from aistructor.coach import Coach
    def fresh():
        c = Coach.__new__(Coach)
        c.config, c._stop_seen, c._stop_last, c._stopped_since, c._stopped_at_sign = C, None, 0.0, None, False
        return c
    c = fresh()  # rolls past
    out = [c._stop_sign(s, True, t / 10) for t, s in enumerate([0.1] * 10 + [0.0] * 10)]
    assert out.count("ran") == 1 and "ok" not in out
    c = fresh()  # stops for 1.5 s, then goes
    seq = [(0.1, True)] * 5 + [(0.12, False)] * 15 + [(0.0, True)] * 10
    out = [c._stop_sign(s, m, t / 10) for t, (s, m) in enumerate(seq)]
    assert out.count("ok") == 1 and "ran" not in out


def test_crossing_a_solid_line_fails():
    p = perception(offset=0.9)
    p.lanes.right_solid = True
    assert [x.type for x in evaluate(p, C)] == [EventType.SOLID_LINE]
    p.lanes.right_solid = False  # dashed: just drifting
    assert [x.type for x in evaluate(p, C)] == [EventType.LANE_DEPARTURE]
