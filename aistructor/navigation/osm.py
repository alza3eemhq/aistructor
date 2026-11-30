"""Road map around the lesson's start point, from OpenStreetMap.

Fetched once from the Overpass API and cached in data/maps, so the car can
plan lessons offline afterwards. The graph keeps what the instructor needs:
roads with direction and lanes, roundabouts, traffic lights, give-way and stop signs.
"""
from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from typing import Optional

import networkx as nx

from .geo import dist

OVERPASS = "https://overpass-api.de/api/interpreter"
DRIVABLE = ("motorway|trunk|primary|secondary|tertiary|unclassified|residential|"
            "motorway_link|trunk_link|primary_link|secondary_link|tertiary_link|living_street")


def fetch(lat: float, lon: float, radius_m: int = 2500, cache_dir: str = os.path.join("data", "maps")) -> dict:
    os.makedirs(cache_dir, exist_ok=True)
    path = os.path.join(cache_dir, f"{lat:.4f}_{lon:.4f}_{radius_m}.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    q = (f'[out:json][timeout:60];(way["highway"~"^({DRIVABLE})$"](around:{radius_m},{lat},{lon}););'
         f'(._;>;);out body;')
    data = urllib.parse.urlencode({"data": q}).encode()
    with urllib.request.urlopen(urllib.request.Request(OVERPASS, data=data, headers={"User-Agent": "aistructor"}),
                                timeout=90) as r:
        osm = json.loads(r.read().decode())
    with open(path, "w", encoding="utf-8") as f:
        json.dump(osm, f)
    return osm


def build_graph(osm: dict) -> nx.DiGraph:
    """Directed road graph. Node attrs: lat, lon, signals, give_way, stop. Edge attrs: length, name,
    highway, lanes, roundabout, way."""
    g = nx.DiGraph()
    nodes = {e["id"]: e for e in osm["elements"] if e["type"] == "node"}
    for e in osm["elements"]:
        if e["type"] != "way":
            continue
        tags = e.get("tags", {})
        ids = [n for n in e["nodes"] if n in nodes]
        roundabout = tags.get("junction") in ("roundabout", "circular")
        oneway = tags.get("oneway") in ("yes", "true", "1") or roundabout or tags.get("highway") == "motorway"
        lanes = tags.get("lanes")
        for a, b in zip(ids, ids[1:]):
            for u in (a, b):
                if u not in g:
                    t = nodes[u].get("tags", {})
                    g.add_node(u, lat=nodes[u]["lat"], lon=nodes[u]["lon"],
                               signals=t.get("highway") == "traffic_signals" or t.get("crossing") == "traffic_signals",
                               give_way=t.get("highway") == "give_way", stop=t.get("highway") == "stop")
            length = dist((nodes[a]["lat"], nodes[a]["lon"]), (nodes[b]["lat"], nodes[b]["lon"]))
            attrs = dict(length=length, name=tags.get("name:ar") or tags.get("name", ""),
                         highway=tags.get("highway", ""), lanes=int(lanes) if str(lanes).isdigit() else 1,
                         roundabout=roundabout, way=e["id"])
            g.add_edge(a, b, **attrs)
            if not oneway:
                g.add_edge(b, a, **attrs)
    # keep the largest strongly connected part so every planned route can come back
    if g.number_of_nodes():
        big = max(nx.strongly_connected_components(g), key=len)
        g = g.subgraph(big).copy()
    return g


def pos(g: nx.DiGraph, n) -> tuple:
    return (g.nodes[n]["lat"], g.nodes[n]["lon"])


def nearest_node(g: nx.DiGraph, p) -> Optional[int]:
    return min(g.nodes, key=lambda n: dist(p, pos(g, n)), default=None)


def load_graph(lat: float, lon: float, radius_m: int = 2500) -> nx.DiGraph:
    return build_graph(fetch(lat, lon, radius_m))
