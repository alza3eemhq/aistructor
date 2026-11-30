"""Small geometry helpers for GPS positions (lat, lon in degrees)."""
from __future__ import annotations

import math

R = 6371000.0


def dist(a, b) -> float:
    """Metres between two (lat, lon) points."""
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


def bearing(a, b) -> float:
    """Compass bearing from a to b, degrees 0..360."""
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    y = math.sin(lo2 - lo1) * math.cos(la2)
    x = math.cos(la1) * math.sin(la2) - math.sin(la1) * math.cos(la2) * math.cos(lo2 - lo1)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def turn_angle(b_in: float, b_out: float) -> float:
    """Signed turn from heading b_in to b_out: positive right, negative left, -180..180."""
    return (b_out - b_in + 540) % 360 - 180


def offset(p, metres_north: float, metres_east: float):
    lat = p[0] + metres_north / R * 180 / math.pi
    lon = p[1] + metres_east / (R * math.cos(math.radians(p[0]))) * 180 / math.pi
    return (lat, lon)


def point_segment_dist(p, a, b) -> tuple[float, float]:
    """Distance from p to segment a-b in metres, and how far along the segment (0..1) the closest point is."""
    lat0 = math.radians(p[0])
    def xy(q):
        return ((q[1] - p[1]) * math.cos(lat0) * R * math.pi / 180, (q[0] - p[0]) * R * math.pi / 180)
    ax, ay = xy(a)
    bx, by = xy(b)
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, -(ax * dx + ay * dy) / L2))
    cx, cy = ax + t * dx, ay + t * dy
    return math.hypot(cx, cy), t
