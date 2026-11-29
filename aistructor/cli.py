"""Command line: aistructor analyze <video> [--out annotated.mp4] [--report trip.json]"""
from __future__ import annotations

import argparse
import sys

from .coach import analyze_video
from .config import CoachConfig
from .vehicle import PROFILES, get_profile


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="aistructor", description="AI street-driving instructor for training cars")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyze", help="analyze a recorded lesson from the road camera")
    a.add_argument("video")
    a.add_argument("--out", help="write an annotated video here")
    a.add_argument("--report", help="write the trip report (JSON) here")
    a.add_argument("--lang", default="ar", choices=["ar", "en"])
    a.add_argument("--stride", type=int, default=1, help="process every Nth frame")
    a.add_argument("--vehicle", default="generic", choices=list(PROFILES), help="vehicle profile for the kit")
    a.add_argument("--hfov", type=float, help="override the road camera's horizontal field of view, degrees")
    args = ap.parse_args(argv)

    profile = get_profile(args.vehicle)
    cfg = profile.apply(CoachConfig(language=args.lang))
    if args.hfov:
        cfg.camera_hfov_deg = args.hfov
    if not profile.measured:
        print(f"note: '{profile.key}' numbers are not measured on the car yet", file=sys.stderr)

    def say(e):
        print(f"[{e.t_start:6.1f}s] {e.severity.value:6s} {e.type.value:20s} {e.message}", flush=True)

    rep = analyze_video(args.video, cfg, out_path=args.out, stride=args.stride, on_event=say)
    print(f"\n{rep.verdict} · {len(rep.fails)} fail · {len(rep.practice)} practice · {rep.duration_s:.1f}s")
    print("not checked by the road camera: " + ", ".join(rep.to_dict()["not_checked"]))
    if args.report:
        rep.to_json(args.report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
