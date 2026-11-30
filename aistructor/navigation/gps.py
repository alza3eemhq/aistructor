"""Where the car is: a GPS receiver in the car (NMEA over USB/serial), or a GPX track
recorded with the lesson video for simulation."""
from __future__ import annotations

import threading
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Optional


def parse_rmc(line: str):
    """$GPRMC/$GNRMC -> (lat, lon, speed_kmh) or None."""
    p = line.strip().split(",")
    if len(p) < 8 or not p[0].endswith("RMC") or p[2] != "A":
        return None
    def deg(v, hemi, width):
        d = float(v[:width]) + float(v[width:]) / 60
        return -d if hemi in ("S", "W") else d
    try:
        return deg(p[3], p[4], 2), deg(p[5], p[6], 3), float(p[7] or 0) * 1.852
    except ValueError:
        return None


class NmeaGps:
    """Reads a GPS receiver in the background: `aistructor live --gps COM3`."""

    def __init__(self, port: str, baud: int = 9600):
        import serial  # pyserial

        self._ser = serial.Serial(port, baud, timeout=1)
        self._fix: Optional[tuple] = None
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        while True:
            try:
                line = self._ser.readline().decode("ascii", "ignore")
            except Exception:
                continue
            fix = parse_rmc(line)
            if fix:
                self._fix = fix

    def position(self, t: float = 0.0):
        return self._fix[:2] if self._fix else None

    def speed_kmh(self, t: float = 0.0):
        return self._fix[2] if self._fix else None


class GpxTrack:
    """A GPX file recorded together with the video; t=0 is the first track point (or `offset_s` later)."""

    def __init__(self, path: str, offset_s: float = 0.0):
        ns = {"g": "http://www.topografix.com/GPX/1/1"}
        root = ET.parse(path).getroot()
        pts = root.findall(".//g:trkpt", ns) or root.findall(".//trkpt")
        rows = []
        for p in pts:
            tt = p.find("g:time", ns)
            if tt is None:
                tt = p.find("time")
            if tt is None:
                continue
            ts = datetime.fromisoformat(tt.text.replace("Z", "+00:00")).timestamp()
            rows.append((ts, float(p.get("lat")), float(p.get("lon"))))
        if not rows:
            raise ValueError("no timed track points in the GPX file")
        t0 = rows[0][0] + offset_s
        self.pts = [(ts - t0, la, lo) for ts, la, lo in rows]

    def _at(self, t: float):
        pts = self.pts
        if t <= pts[0][0]:
            return 0, 0.0
        for i in range(1, len(pts)):
            if pts[i][0] >= t:
                a, b = pts[i - 1], pts[i]
                f = (t - a[0]) / ((b[0] - a[0]) or 1)
                return i, f
        return len(pts) - 1, 1.0

    def position(self, t: float):
        i, f = self._at(t)
        if i == 0:
            return self.pts[0][1:]
        a, b = self.pts[i - 1], self.pts[i]
        return (a[1] + f * (b[1] - a[1]), a[2] + f * (b[2] - a[2]))

    def speed_kmh(self, t: float):
        from .geo import dist
        a, b = self.position(max(t - 1, 0)), self.position(t + 1)
        return dist(a, b) / 2 * 3.6
