"""The instructor plans the lesson route.

From the start point, the route goes out and comes back, collecting what the
lesson's stage needs: roundabouts for the roundabout stage, traffic lights for
junctions, multi-lane roads for lane changes, quiet streets for the basics.
Then it is cut into maneuvers the instructor will give as instructions.
"""
from __future__ import annotations

import json
import random
from dataclasses import asdict, dataclass, field
from typing import Optional

import networkx as nx

from .geo import bearing, turn_angle
from .osm import nearest_node, pos

AVG_SPEED = 7.0  # m/s in town with stops, about 25 km/h

ORDINAL_AR = ["الأول", "الثاني", "الثالث", "الرابع", "الخامس", "السادس"]
ORDINAL_EN = ["first", "second", "third", "fourth", "fifth", "sixth"]


@dataclass
class Maneuver:
    index: int  # position in the route's node list
    lat: float
    lon: float
    kind: str  # "turn", "roundabout", "signals", "lane_change", "pull_over", "move_off", "arrive"
    direction: str = "straight"  # "right", "left", "straight", "uturn"
    exit_no: int = 0  # for roundabouts
    lane: str = "any"  # lane to take before it: "right", "left", "any"
    road: str = ""

    def text(self, language: str = "ar", metres: Optional[float] = None) -> str:
        ar = language == "ar"
        pre = ""
        if metres and metres >= 60:
            m = int(round(metres / 50.0) * 50)
            pre = f"بعد {m} متر، " if ar else f"In {m} metres, "
        d_ar = {"right": "يمينًا", "left": "يسارًا", "straight": "للأمام", "uturn": "للخلف"}
        lane_ar = {"right": "والزم المسار الأيمن", "left": "والزم المسار الأيسر"}
        lane_en = {"right": "keep to the right lane", "left": "keep to the left lane"}
        if self.kind == "roundabout":
            n = min(self.exit_no, 6) - 1
            if ar:
                s = f"{pre}عند الدوّار، خذ المخرج {ORDINAL_AR[n]}"
                return s + (f"، {lane_ar[self.lane]}" if self.lane in lane_ar else "") + "."
            s = f"{pre}at the roundabout, take the {ORDINAL_EN[n]} exit"
            return (s + (f", {lane_en[self.lane]}" if self.lane in lane_en else "") + ".").capitalize()
        if self.kind == "turn":
            if self.direction == "uturn":
                return f"{pre}التفّ للخلف عندما يكون ذلك مسموحًا." if ar else f"{pre}make a U-turn where allowed."
            return (f"{pre}انعطف {d_ar[self.direction]}." if ar else
                    (f"{pre}turn {self.direction}.").capitalize())
        if self.kind == "signals":
            return f"{pre}تابع للأمام عند الإشارة الضوئية." if ar else (f"{pre}go straight on at the lights.").capitalize()
        if self.kind == "lane_change":
            return (f"انتقل إلى المسار {'الأيسر' if self.direction == 'left' else 'الأيمن'}." if ar
                    else f"Move into the {self.direction} lane.")
        if self.kind == "pull_over":
            return "توقّف على يمين الطريق بأمان." if ar else "Pull over safely on the right."
        if self.kind == "move_off":
            return "انطلق عندما يكون الطريق آمنًا." if ar else "Move off when it is safe."
        if self.kind == "arrive":
            if self.direction == "drop":
                return "وصلنا إلى مكان النزول، توقّف بأمان. انتهت الحصة." if ar else \
                    "We have reached the drop-off point. Stop safely; the lesson is over."
            return "وصلنا إلى نقطة البداية، توقّف بأمان. انتهت الحصة." if ar else \
                "We are back at the start. Stop safely; the lesson is over."
        return ""


@dataclass
class Route:
    nodes: list
    coords: list
    maneuvers: list = field(default_factory=list)
    stage: str = ""
    length_m: float = 0.0
    roundabouts: int = 0
    signals: int = 0
    duration_s: float = 0.0  # expected driving time at a learner's pace
    asked_min: float = 0.0  # the lesson length the instructor asked for
    loop: bool = True  # the learner gets out where they got in

    @property
    def minutes(self) -> float:
        return round((self.duration_s or self.length_m / AVG_SPEED) / 60, 1)

    @property
    def too_long(self) -> bool:
        """Even the most direct way to the drop-off point takes longer than the lesson."""
        return bool(self.asked_min) and self.minutes > self.asked_min * 1.1

    def to_dict(self) -> dict:
        return {"stage": self.stage, "length_m": round(self.length_m), "minutes": self.minutes,
                "roundabouts": self.roundabouts, "signals": self.signals, "duration_s": round(self.duration_s),
                "asked_min": self.asked_min, "loop": self.loop, "nodes": self.nodes,
                "coords": self.coords, "maneuvers": [asdict(m) for m in self.maneuvers]}

    @staticmethod
    def from_dict(d: dict) -> "Route":
        r = Route(nodes=d["nodes"], coords=[tuple(c) for c in d["coords"]], stage=d.get("stage", ""),
                  length_m=d.get("length_m", 0), roundabouts=d.get("roundabouts", 0), signals=d.get("signals", 0),
                  duration_s=d.get("duration_s", 0), asked_min=d.get("asked_min", 0), loop=d.get("loop", True))
        r.maneuvers = [Maneuver(**m) for m in d.get("maneuvers", [])]
        return r

    def save(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=1)

    @staticmethod
    def load(path: str) -> "Route":
        with open(path, encoding="utf-8") as f:
            return Route.from_dict(json.load(f))


def roundabout_entries(g: nx.DiGraph) -> set:
    """Nodes where a normal road joins a roundabout."""
    out = set()
    for u, v, d in g.edges(data=True):
        if not d["roundabout"] and any(g.edges[v, w]["roundabout"] for w in g.successors(v)):
            out.add(v)
    return out


def stage_targets(g: nx.DiGraph, stage: str) -> dict:
    """Node -> how much the stage wants to pass through it."""
    rb = roundabout_entries(g)
    sig = {n for n, d in g.nodes(data=True) if d.get("signals")}
    main = ("trunk", "primary", "secondary", "tertiary")
    multi = {u for u, v, d in g.edges(data=True) if d.get("lanes", 1) >= 2 and d.get("highway") in main}
    w = {}
    if stage in ("roundabouts",):
        w.update({n: 3.0 for n in rb})
    elif stage in ("junctions",):
        w.update({n: 3.0 for n in sig})
        w.update({n: 1.0 for n in rb})
    elif stage in ("observation",):
        w.update({n: 2.0 for n in multi})
    elif stage in ("basics", "assessment"):
        quiet = {u for u, v, d in g.edges(data=True) if d.get("highway") in ("residential", "living_street", "unclassified")}
        w.update({n: 1.0 for n in quiet})
    else:  # full drive and mock test: a mix
        w.update({n: 2.0 for n in rb})
        w.update({n: 2.0 for n in sig})
        w.update({n: 1.0 for n in multi})
    # a stop inside a roundabout would split one roundabout into two instructions: aim only at its entries
    ring = {u for u, v, d in g.edges(data=True) if d["roundabout"]} | {v for u, v, d in g.edges(data=True) if d["roundabout"]}
    # and never down a dead end or into a cul-de-sac, where the only way on is to turn round
    core = through_streets(g)
    return {n: x for n, x in w.items() if (n not in ring or n in rb) and n in core}


def through_streets(g: nx.DiGraph) -> set:
    """Nodes you can drive through and carry on: the road network without its dead-end branches."""
    if "core" not in g.graph:
        und = nx.Graph(g.to_undirected(as_view=True))
        und.remove_edges_from(list(nx.bridges(und)))
        g.graph["core"] = max(nx.connected_components(und), key=len) if und.number_of_nodes() else set()
    return g.graph["core"]


# Learner speeds on each kind of road (m/s), and the time lost at lights and roundabouts.
SPEED = {"motorway": 22.0, "trunk": 19.0, "primary": 14.0, "secondary": 12.5, "tertiary": 11.0,
         "unclassified": 9.0, "residential": 8.0, "living_street": 5.0, "service": 5.0}
LIGHT_S, ROUNDABOUT_S = 25.0, 12.0


def lesson_area(meet, drop=None, radius_m: int = 2500) -> tuple:
    """Centre and radius of the map to load so that both the meeting and the drop-off point fit."""
    if drop is None:
        return meet[0], meet[1], radius_m
    from .geo import dist
    mid = ((meet[0] + drop[0]) / 2, (meet[1] + drop[1]) / 2)
    return mid[0], mid[1], int(max(radius_m, dist(meet, drop) / 2 + 2000))


def add_times(g: nx.DiGraph) -> nx.DiGraph:
    """Driving time on every road piece: its length at a learner's speed, plus the wait at its end."""
    if g.graph.get("timed"):
        return g
    for u, v, d in g.edges(data=True):
        hw = d.get("highway", "").replace("_link", "")
        t = d["length"] / SPEED.get(hw, 9.0)
        if g.nodes[v].get("signals"):
            t += LIGHT_S
        if not d["roundabout"] and any(g.edges[v, w]["roundabout"] for w in g.successors(v)):
            t += ROUNDABOUT_S
        d["time"] = t
    g.graph["timed"] = True
    return g


def plan(g: nx.DiGraph, start, stage: str = "test_route", minutes: float = 40, seed: Optional[int] = None,
         end=None) -> Route:
    """The lesson route, chosen by the instructor: from the meeting point to where the learner gets
    out (the same place when `end` is not given), lasting about `minutes`, passing what the stage trains."""
    rng = random.Random(seed)
    add_times(g)
    s = nearest_node(g, start)
    e = nearest_node(g, end) if end is not None else s
    targets = stage_targets(g, stage)
    budget = minutes * 60 * 0.95  # a little spare: the way back can cross a roundabout or two
    path, spent, cur, visited, recent = [s], 0.0, s, {s}, []
    to_end = nx.single_source_dijkstra_path_length(g.reverse(copy=False), e, weight="time")
    entries = roundabout_entries(g)
    ring = g.edge_subgraph([(u, v) for u, v, d in g.edges(data=True) if d["roundabout"]])
    while True:
        # no turning straight back the way we came
        view = nx.restricted_view(g, [], [(cur, path[-2])]) if len(path) > 1 else g
        d, paths = nx.single_source_dijkstra(view, cur, cutoff=300, weight="time")
        if not any(25 <= d.get(n, 1e9) <= 300 for n in targets):  # boxed in: turning round is the only way on
            d, paths = nx.single_source_dijkstra(g, cur, cutoff=300, weight="time")

        def fits(n, dn):  # a roundabout also costs the drive round it
            return spent + dn + (60 if n in entries else 0) + to_end.get(n, 1e9) <= budget
        cands = [(n, d[n]) for n in targets if n not in visited and 25 <= d.get(n, 1e9) <= 300 and fits(n, d[n])]
        if not cands and spent < budget * 0.8:  # everything nearby done once: practise it again, like an instructor
            cands = [(n, d[n]) for n in targets if n not in recent and 25 <= d.get(n, 1e9) <= 300 and fits(n, d[n])]
        if not cands:
            break
        cands.sort(key=lambda x: -targets[x[0]] / (x[1] + 40))
        # no U-turns through the gap in the central reserve either: try the best few that need none
        ok = [c for c in cands[:12] if not _has_uturn(g, path[-4:] + paths[c[0]][1:])]
        n, dn = rng.choice(ok[:3] or cands[:3])
        recent = (recent + [n])[-3:]
        seg = paths[n]
        path += seg[1:]
        spent += dn
        visited.update(seg)
        cur = n
        if n in entries and g.edges[path[-2], n]["roundabout"]:  # reached it going round already: leave here
            outs = [w for w in g.successors(n) if not g.edges[n, w]["roundabout"]]
            if outs:
                w = rng.choice(outs)
                path.append(w)
                spent += g.edges[n, w]["time"]
                visited.add(w)
                cur = w
        elif n in entries:  # drive through the roundabout and leave by another exit
            came_from = path[-2]
            exits = [x for x in entries if x != n and x in ring and nx.has_path(ring, n, x)]
            rng.shuffle(exits)
            for x in exits:
                outs = [w for w in g.successors(x) if not g.edges[x, w]["roundabout"] and w != came_from]
                if not outs:
                    continue
                w = rng.choice(outs)
                arc = nx.shortest_path(ring, n, x, weight="length") + [w]
                path += arc[1:]
                spent += nx.path_weight(g, arc, "time")
                visited.update(arc)
                cur = w
                break
    if cur != e:
        try:
            last = nx.shortest_path(nx.restricted_view(g, [], [(cur, path[-2])]) if len(path) > 1 else g,
                                    cur, e, weight="time")
        except nx.NetworkXNoPath:
            last = nx.shortest_path(g, cur, e, weight="time")
        path += last[1:]
    path = _no_laps(g, path)
    route = Route(nodes=path, coords=[pos(g, n) for n in path], stage=stage,
                  length_m=nx.path_weight(g, path, "length") if len(path) > 1 else 0.0,
                  duration_s=nx.path_weight(g, path, "time") if len(path) > 1 else 0.0,
                  asked_min=float(minutes), loop=e == s)
    route.maneuvers = maneuvers(g, path)
    route.maneuvers[-1].direction = "start" if route.loop else "drop"
    route.roundabouts = sum(1 for m in route.maneuvers if m.kind == "roundabout")
    route.signals = sum(1 for n in path if g.nodes[n].get("signals"))
    return route


def _has_uturn(g: nx.DiGraph, nodes: list, within_m: float = 80.0) -> bool:
    """Does the way turn back on itself within a short distance (a U-turn, made in one go or in pieces)?"""
    from .geo import dist
    pts = [pos(g, n) for n in nodes]
    for i in range(1, len(pts) - 1):
        if any(g.edges[nodes[k], nodes[k + 1]]["roundabout"] for k in range(max(0, i - 1), min(i + 1, len(nodes) - 1))):
            continue  # going round a roundabout is not a U-turn
        b_in, run = bearing(pts[i - 1], pts[i]), 0.0
        for j in range(i, len(pts) - 1):
            if g.edges[nodes[j], nodes[j + 1]]["roundabout"]:
                break
            if dist(pts[j], pts[j + 1]) > 3 and abs(turn_angle(b_in, bearing(pts[j], pts[j + 1]))) > 150:
                return True
            run += dist(pts[j], pts[j + 1])
            if run > within_m:
                break
    return False


def _no_laps(g: nx.DiGraph, path: list) -> list:
    """Drop any extra lap of a roundabout: once round, then out."""
    out, run = [], {}
    for n in path:
        if out and g.edges[out[-1], n]["roundabout"]:
            if n in run:  # back where this lap began: cut the lap out
                del out[run[n] + 1:]
                run = {k: i for k, i in run.items() if i <= run[n]}
                continue
        else:
            run = {}
        run[n] = len(out)
        out.append(n)
    return out


def _direction(angle: float) -> str:
    if abs(angle) < 30:
        return "straight"
    if abs(angle) > 150:
        return "uturn"
    return "right" if angle > 0 else "left"


def maneuvers(g: nx.DiGraph, path: list) -> list:
    """What the instructor says along the path. A big junction is drawn on the map as several short
    pieces (slip roads, the gap in the central reserve); the learner sees one junction, so each is
    judged on the road some 30 m before and after it, and pieces close together become one instruction."""
    from .geo import dist

    pts = [pos(g, n) for n in path]
    cum = [0.0]
    for p, q in zip(pts, pts[1:]):
        cum.append(cum[-1] + dist(p, q))

    def back(i, m=30.0):
        k = i
        while k > 0 and cum[i] - cum[k] < m:
            k -= 1
        return pts[k]

    def ahead(i, m=30.0):
        k = i
        while k < len(pts) - 1 and cum[k] - cum[i] < m:
            k += 1
        return pts[k]

    def angle(i, j):  # from the road into node i to the road out of node j
        return turn_angle(bearing(back(i), pts[i]), bearing(pts[j], ahead(j)))

    raw, i = [], 1  # (maneuver, index where it ends)
    und = g.to_undirected(as_view=True)
    while i < len(path) - 1:
        a, n, b = path[i - 1], path[i], path[i + 1]
        e_in, e_out = g.edges[a, n], g.edges[n, b]
        if not e_in["roundabout"] and e_out["roundabout"]:
            # entering a roundabout: count exits until we leave it
            j, exits = i, 0
            while j < len(path) - 1 and g.edges[path[j], path[j + 1]]["roundabout"]:
                k = path[j]
                if j > i and any(not g.edges[k, w]["roundabout"] for w in g.successors(k)):
                    exits += 1
                j += 1
            exit_no = exits + 1
            direction = _direction(angle(i, j))
            lane = "right" if direction == "right" or exit_no == 1 else ("left" if direction in ("left", "uturn") else "any")
            raw.append((Maneuver(i, *pts[i], "roundabout", direction, exit_no, lane,
                                 g.edges[path[j], path[min(j + 1, len(path) - 1)]].get("name", "")), j))
            i = j + 1
            continue
        if e_in["roundabout"]:
            i += 1
            continue
        branches = len(set(und.neighbors(n)))
        if branches >= 3:
            ang = angle(i, i)
            if abs(ang) >= 30:
                d = _direction(ang)
                raw.append((Maneuver(i, *pts[i], "turn", d, 0, d if d in ("right", "left") else "any",
                                     e_out.get("name", "")), i))
            elif g.nodes[n].get("signals"):
                raw.append((Maneuver(i, *pts[i], "signals", "straight", 0, "any", e_out.get("name", "")), i))
        i += 1

    out = []  # [maneuver, end index]
    for m, end in raw:
        if out and cum[m.index] - cum[out[-1][1]] < 50:  # part of the junction just announced
            prev, pend = out[-1]
            if prev.kind == "roundabout" or m.kind == "signals":
                continue  # leaving the roundabout, or the lights at the junction we turn at
            if m.kind == "roundabout":
                out[-1] = [m, end]  # the turn was only the way onto the roundabout
                continue
            net = angle(prev.index, end)  # one junction crossed in pieces: what does it add up to?
            if abs(net) < 30:
                prev.kind, prev.direction, prev.lane = "signals", "straight", "any"
                if not any(g.nodes[path[k]].get("signals") for k in range(prev.index, end + 1)):
                    out.pop()
                    continue
            else:
                d = _direction(net)
                prev.kind, prev.direction, prev.lane, prev.road = "turn", d, d if d in ("right", "left") else "any", m.road
            out[-1][1] = end
            continue
        out.append([m, end])
    res = [m for m, _ in out]
    res.append(Maneuver(len(path) - 1, *pts[-1], "arrive"))
    return res


def route_svg(route: Route, w: int = 560, h: int = 440) -> str:
    """The route drawn without any map service: works offline, in the car and in reports."""
    import math

    lats = [c[0] for c in route.coords]
    lons = [c[1] for c in route.coords]
    k = math.cos(math.radians(sum(lats) / len(lats)))
    x0, x1 = min(lons) * k, max(lons) * k
    y0, y1 = min(lats), max(lats)
    pad = 36
    sc = min((w - 2 * pad) / max(x1 - x0, 1e-9), (h - 2 * pad) / max(y1 - y0, 1e-9))

    def xy(c):
        return (pad + (c[1] * k - x0) * sc, h - pad - (c[0] - y0) * sc)

    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in map(xy, route.coords))
    sx, sy = xy(route.coords[0])
    ex, ey = xy(route.coords[-1])
    marks = []
    for n, m in enumerate(route.maneuvers, 1):
        if m.kind == "arrive":
            continue
        x, y = xy((m.lat, m.lon))
        fill = "#F5A524" if m.kind == "roundabout" else ("#E5484D" if m.kind == "signals" else "#FFFFFF")
        marks.append(f"<g><title>{n}. {m.text('ar')}</title><circle cx='{x:.1f}' cy='{y:.1f}' r='10' fill='{fill}' "
                     f"stroke='#111' stroke-width='2'/><text x='{x:.1f}' y='{y + 4:.1f}' font-size='11' "
                     f"text-anchor='middle' font-family='sans-serif' fill='#111'>{n}</text></g>")
    return (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {w} {h}' width='100%' height='100%' "
            f"style='background:#16181c'>"
            f"<polyline points='{pts}' fill='none' stroke='#3FD35E' stroke-width='5' stroke-linejoin='round' "
            f"stroke-linecap='round' opacity='.9'/>{''.join(marks)}"
            + ("" if route.loop else
               f"<circle cx='{ex:.1f}' cy='{ey:.1f}' r='9' fill='#E5484D' stroke='#fff' stroke-width='3'/>"
               f"<text x='{ex + 14:.1f}' y='{ey + 4:.1f}' font-size='12' fill='#fff' font-family='sans-serif'>"
               f"النزول</text>")
            + f"<circle cx='{sx:.1f}' cy='{sy:.1f}' r='9' fill='#3FD35E' stroke='#fff' stroke-width='3'/>"
            f"<text x='{sx + 14:.1f}' y='{sy + 4:.1f}' font-size='12' fill='#fff' font-family='sans-serif'>"
            f"{'الالتقاء والنزول' if route.loop else 'الالتقاء'}</text></svg>")


def route_map_html(route: Route, title: str = "AIstructor route") -> str:
    """The route for the instructor: drawn offline at once, and on a dark street map (or satellite)
    when the internet allows. The tiles come from Esri: OpenStreetMap's and CARTO's tile servers
    refuse pages opened from a file."""
    pts = json.dumps(route.coords)
    kinds = {"roundabout": ("#F5A524", 7), "signals": ("#E5484D", 6), "turn": ("#FFFFFF", 4)}
    marks = json.dumps([[m.lat, m.lon, f"{k + 1}. {m.text('ar')}", *kinds.get(m.kind, ("#FFFFFF", 4))]
                        for k, m in enumerate(route.maneuvers) if m.kind != "arrive"], ensure_ascii=False)
    meet = "الالتقاء والنزول" if route.loop else "الالتقاء"
    info = (f"{route.length_m / 1000:.1f} كم · حوالي {route.minutes:.0f} دقيقة · "
            f"دوّارات {route.roundabouts} · إشارات {route.signals}")
    esri = "https://server.arcgisonline.com/ArcGIS/rest/services/"
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{title}</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<style>
html,body,#m{{height:100%;margin:0;background:#0f1114;font-family:system-ui,"Segoe UI",Tahoma,sans-serif}}
.card{{position:absolute;z-index:1000;top:14px;right:14px;background:rgba(17,19,23,.88);color:#eee;
  border:1px solid #2a2e35;border-radius:14px;padding:10px 14px;direction:rtl;font-size:14px;backdrop-filter:blur(6px)}}
.card b{{color:#3FD35E}} .legend span{{display:inline-block;width:10px;height:10px;border-radius:50%;margin:0 4px 0 10px}}
.pin{{background:#3FD35E;color:#0f1114;font-weight:700;border-radius:999px;padding:3px 10px;white-space:nowrap;
  box-shadow:0 0 0 3px rgba(63,211,94,.35)}}
.pin.end{{background:#E5484D;color:#fff;box-shadow:0 0 0 3px rgba(229,72,77,.35)}}
.leaflet-tooltip{{direction:rtl;font-size:13px}}
</style></head><body><div id="m">{route_svg(route)}</div>
<div class="card"><b>AIstructor</b> · {info}<div class="legend" style="margin-top:6px;opacity:.85">
<span style="background:#F5A524"></span>دوّار<span style="background:#E5484D"></span>إشارة<span style="background:#fff"></span>انعطاف</div></div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script><script>
if (window.L) {{ var el=document.getElementById('m'); el.innerHTML='';
var m=L.map('m',{{zoomControl:false}}); L.control.zoom({{position:'bottomleft'}}).addTo(m);
var dark=L.layerGroup([
  L.tileLayer('{esri}Canvas/World_Dark_Gray_Base/MapServer/tile/{{z}}/{{y}}/{{x}}',{{maxZoom:16,attribution:'Tiles © Esri'}}),
  L.tileLayer('{esri}Canvas/World_Dark_Gray_Reference/MapServer/tile/{{z}}/{{y}}/{{x}}',{{maxZoom:16}})]).addTo(m);
var sat=L.layerGroup([
  L.tileLayer('{esri}World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}',{{maxZoom:19,attribution:'Tiles © Esri'}}),
  L.tileLayer('{esri}Reference/World_Transportation/MapServer/tile/{{z}}/{{y}}/{{x}}',{{maxZoom:19}})]);
L.control.layers({{'خريطة':dark,'قمر صناعي':sat}},null,{{position:'bottomright'}}).addTo(m);
var P={pts};
L.polyline(P,{{color:'#3FD35E',weight:14,opacity:.18}}).addTo(m);
var line=L.polyline(P,{{color:'#3FD35E',weight:5,opacity:.95,lineJoin:'round'}}).addTo(m);
m.fitBounds(line.getBounds(),{{padding:[40,40]}});
{marks}.forEach(function(p){{L.circleMarker([p[0],p[1]],{{radius:p[4],color:'#0f1114',weight:2,fillColor:p[3],fillOpacity:1}})
  .addTo(m).bindTooltip(p[2],{{direction:'top'}});}});
function pin(at,text,cls){{L.marker(at,{{icon:L.divIcon({{className:'',html:'<div class="pin '+cls+'">'+text+'</div>',iconSize:null}})}}).addTo(m);}}
pin(P[0],'{meet}','');
if (!{str(route.loop).lower()}) pin(P[P.length-1],'النزول','end'); }}
</script></body></html>"""
