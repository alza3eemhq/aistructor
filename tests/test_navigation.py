"""A small test town: a grid of two-way streets, traffic lights, and a roundabout in the middle."""
import math

from aistructor.navigation.geo import dist, offset
from aistructor.navigation.osm import build_graph

ORIGIN = (24.2075, 55.7447)  # Al Ain


def town():
    els, nid, wid = [], [1], [1]

    def node(p, **tags):
        n = {"type": "node", "id": nid[0], "lat": p[0], "lon": p[1]}
        if tags:
            n["tags"] = tags
        els.append(n)
        nid[0] += 1
        return n["id"]

    def way(ids, **tags):
        els.append({"type": "way", "id": wid[0], "nodes": ids, "tags": {"highway": "residential", **tags}})
        wid[0] += 1

    step = 300
    grid = {}
    for i in range(5):
        for j in range(5):
            if (i, j) == (2, 2):
                continue  # the roundabout sits here
            sig = {"highway": "traffic_signals"} if (i + j) % 3 == 0 else {}
            grid[i, j] = node(offset(ORIGIN, i * step, j * step), **sig)
    centre = offset(ORIGIN, 2 * step, 2 * step)
    ring = [node(offset(centre, 40 * math.cos(a), 40 * math.sin(a)))
            for a in [k * math.pi / 4 for k in range(8)]]  # k=0 north, k=2 east, k=4 south, k=6 west
    # counter-clockwise (UAE): north -> west -> south -> east
    order = [ring[0], ring[7], ring[6], ring[5], ring[4], ring[3], ring[2], ring[1], ring[0]]
    way(order, junction="roundabout", lanes="2")
    arms = {(3, 2): ring[0], (1, 2): ring[4], (2, 3): ring[2], (2, 1): ring[6]}
    for i in range(5):
        row = [grid[i, j] if (i, j) in grid else None for j in range(5)]
        seg = []
        for j in range(5):
            if row[j] is None:
                way(seg + [arms[(2, 1)]], lanes="2") if seg else None
                seg = [arms[(2, 3)]]
            else:
                seg.append(row[j])
        way(seg, lanes="2" if i == 2 else "1")
    for j in range(5):
        seg = []
        for i in range(5):
            if (i, j) not in grid:
                way(seg + [arms[(1, 2)]]) if seg else None
                seg = [arms[(3, 2)]]
            else:
                seg.append(grid[i, j])
        way(seg)
    return build_graph({"elements": els})


def test_town_graph_has_roundabout_and_lights():
    g = town()
    assert any(d["roundabout"] for _, _, d in g.edges(data=True))
    assert any(d["signals"] for _, d in g.nodes(data=True))


def test_roundabout_stage_plans_a_loop_through_roundabouts():
    from aistructor.navigation.planner import plan
    g = town()
    r = plan(g, ORIGIN, "roundabouts", minutes=25, seed=1)
    assert r.nodes[0] == r.nodes[-1]                       # comes back to the start
    assert r.roundabouts >= 1
    rb = [m for m in r.maneuvers if m.kind == "roundabout"]
    assert all(1 <= m.exit_no <= 4 for m in rb)
    assert "عند الدوّار، خذ المخرج" in rb[0].text("ar")
    assert r.maneuvers[-1].kind == "arrive"


def test_roundabout_exit_numbers_and_lanes():
    import networkx as nx
    from aistructor.navigation.osm import nearest_node
    from aistructor.navigation.planner import maneuvers
    g = town()
    south = nearest_node(g, offset(ORIGIN, 300, 600))       # grid (1,2), below the roundabout
    north = nearest_node(g, offset(ORIGIN, 900, 600))       # grid (3,2), straight across
    east = nearest_node(g, offset(ORIGIN, 600, 900))        # grid (2,3), to the right
    west = nearest_node(g, offset(ORIGIN, 600, 300))        # grid (2,1), to the left
    def rb(target):
        # go through the roundabout: leave the start and reach the target only via its arms
        h = g.copy()
        ring = {n for u, v, d in g.edges(data=True) if d["roundabout"] for n in (u, v)}
        h.remove_edges_from([(south, w) for w in list(h.successors(south)) if w not in ring])
        h.remove_edges_from([(w, target) for w in list(h.predecessors(target)) if w not in ring])
        p = nx.shortest_path(h, south, target, weight="length")
        return next(m for m in maneuvers(g, p) if m.kind == "roundabout")
    right, ahead, left = rb(east), rb(north), rb(west)
    assert (right.exit_no, right.direction, right.lane) == (1, "right", "right")
    assert (ahead.exit_no, ahead.direction) == (2, "straight")
    assert (left.exit_no, left.direction, left.lane) == (3, "left", "left")


def _p(t, **kw):
    from aistructor.types import LaneEstimate, Perception
    lanes = kw.pop("lanes", LaneEstimate())
    return Perception(t=t, frame_size=(1280, 720), detections=[], lanes=lanes, **kw)


def _drive(route, speed=8.0, dt=0.5):
    """Positions along the route at a steady speed."""
    from aistructor.navigation.geo import dist
    pts, t = [], 0.0
    for a, b in zip(route.coords, route.coords[1:]):
        n = max(1, int(dist(a, b) / (speed * dt)))
        for k in range(n):
            f = k / n
            pts.append((t, (a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1]))))
            t += dt
    pts.append((t, route.coords[-1]))
    return pts


def test_instructor_gives_directions_ahead_and_marks_them_done():
    from aistructor.navigation import Instructor, plan
    r = plan(town(), ORIGIN, "roundabouts", minutes=15, seed=3)
    ins = Instructor(r, "roundabouts", "ar")
    said = []
    for t, pos in _drive(r):
        cues, events = ins.update(_p(t, moving=True), t, pos)
        said += [c.text for c in cues]
        assert not events
    assert any(s.startswith("بعد ") and "متر" in s for s in said)       # announced ahead
    assert any("عند الدوّار، خذ المخرج" in s for s in said)
    assert said[-1].startswith("وصلنا")
    assert ins.summary()["given"] >= len(r.maneuvers) - 1
    assert all(g["done"] for g in ins.summary()["instructions"])


def test_leaving_the_route_is_noticed():
    from aistructor.navigation import Instructor, plan
    from aistructor.navigation.geo import offset
    r = plan(town(), ORIGIN, "test_route", minutes=15, seed=3)
    ins = Instructor(r, "test_route", "ar")
    drive = _drive(r)
    said, evs = [], []
    for t, pos in drive[:40]:
        said += [c.text for c in ins.update(_p(t, moving=True), t, pos)[0]]
    t0, last = drive[40][0], drive[40][1]
    for k in range(40):  # wander 200 m away from the route
        cues, events = ins.update(_p(t0 + k * 0.5, moving=True), t0 + k * 0.5, offset(last, 0, 5 * k + 60))
        said += [c.text for c in cues]
        evs += events
    assert ins.off_route and any("خرجت عن الطريق" in s for s in said)


def test_lane_change_command_checked_and_timed_out():
    from aistructor.navigation import Instructor
    from aistructor.types import EventType, LaneEstimate
    ins = Instructor(None, "observation", "ar", lane_every_s=60)
    dashed = LaneEstimate(left=(0, 0, 1, 1), right=(2, 0, 3, 1), offset=0.0, left_solid=False, right_solid=False)
    cues, _ = ins.update(_p(61, moving=True, lanes=dashed), 61)
    assert cues and "انتقل إلى المسار الأيسر" in cues[0].text
    evs = []
    for t in range(62, 85):  # never moves over
        evs += ins.update(_p(t, moving=True, lanes=dashed), t)[1]
    assert [e.type for e in evs] == [EventType.INSTRUCTION_NOT_FOLLOWED]


def test_pull_over_then_move_off_needs_a_left_check():
    from aistructor.navigation import Instructor
    from aistructor.types import EventType
    ins = Instructor(None, "basics", "ar", pull_over_every_s=40)
    cues, _ = ins.update(_p(41, moving=True), 41)
    assert "توقّف على يمين الطريق" in cues[0].text
    said, evs = [], []
    for t in range(42, 60):
        moving = t >= 55
        c, e = ins.update(_p(t, moving=moving if t > 44 else True), t, last_check={"left": float("-inf")})
        said += [x.text for x in c]
        evs += e
    assert any("انطلق" in s for s in said)
    assert [e.type for e in evs] == [EventType.NO_MIRROR_CHECK]          # moved off without looking left


def test_gps_sentences_and_tracks(tmp_path):
    from aistructor.navigation.gps import GpxTrack, parse_rmc
    fix = parse_rmc("$GPRMC,083559.00,A,2412.4500,N,05544.6820,E,10.0,90.0,301126,,,A*57")
    assert abs(fix[0] - 24.2075) < 1e-3 and abs(fix[1] - 55.7447) < 1e-3 and abs(fix[2] - 18.52) < 0.01
    assert parse_rmc("$GPRMC,083559.00,V,,,,,,,301126,,,N*00") is None   # no fix yet
    gpx = tmp_path / "t.gpx"
    gpx.write_text('<gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>'
                   '<trkpt lat="24.0" lon="55.0"><time>2026-11-30T08:00:00Z</time></trkpt>'
                   '<trkpt lat="24.001" lon="55.0"><time>2026-11-30T08:00:10Z</time></trkpt>'
                   '</trkseg></trk></gpx>')
    tr = GpxTrack(str(gpx))
    assert abs(tr.position(5)[0] - 24.0005) < 1e-6 and 35 < tr.speed_kmh(5) < 45   # 111 m in 10 s


def test_meeting_point_to_a_different_drop_off_within_the_lesson_time():
    from aistructor.navigation.planner import Route, plan
    g = town()
    drop = offset(ORIGIN, 1200, 1200)  # the far corner of the town
    for minutes in (10, 20, 30):
        r = plan(g, ORIGIN, "test_route", minutes=minutes, seed=2, end=drop)
        assert dist(r.coords[0], ORIGIN) < 5 and dist(r.coords[-1], drop) < 5
        assert not r.loop and r.maneuvers[-1].direction == "drop"
        assert "مكان النزول" in r.maneuvers[-1].text("ar")
        assert r.minutes <= minutes * 1.1  # fits the lesson
        if minutes == 30:
            assert r.minutes >= 20  # and uses it, instead of driving straight there
    short = plan(g, ORIGIN, "test_route", minutes=1, end=drop)
    assert short.too_long  # the drop-off is too far for the time given: the instructor is told
    back = Route.from_dict(r.to_dict())
    assert not back.loop and back.duration_s == round(r.duration_s)


def test_one_lap_of_a_roundabout_at_most():
    from aistructor.navigation.planner import _no_laps
    g = town()
    ring = [u for u, v, d in g.edges(data=True) if d["roundabout"]]
    start = ring[0]
    lap, n = [start], start
    for _ in range(12):  # 12 steps round an 8-node ring: one and a half laps
        n = next(w for w in g.successors(n) if g.edges[n, w]["roundabout"])
        lap.append(n)
    out = _no_laps(g, lap)
    assert len(out) == len(set(out)) and out[0] == start and out[-1] == lap[-1]
