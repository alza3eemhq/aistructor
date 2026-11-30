"""Command line.

    aistructor sim                                   simulation: upload videos in the browser
    aistructor analyze road.mp4 [--cam left_rear=l.mp4 ...]   simulation from the command line
    aistructor live --cam road=0 --cam cabin=1 ...   official: live cameras in the car
    aistructor cabin-test                            try the cabin camera on the laptop webcam
"""
from __future__ import annotations

import argparse
import os
import sys
import time

from .config import CoachConfig
from .rig import parse_source
from .vehicle import PROFILES, ROLES, get_profile


def _cams(pairs: list[str]) -> dict:
    out = {}
    for p in pairs or []:
        if "=" not in p:
            raise SystemExit(f"--cam needs role=source, got '{p}'. Roles: {', '.join(ROLES)}")
        role, src = p.split("=", 1)
        out[role.strip()] = parse_source(src.strip())
    return out


def _config(args) -> CoachConfig:
    profile = get_profile(args.vehicle)
    cfg = profile.apply(CoachConfig(language=args.lang))
    if getattr(args, "hfov", None):
        cfg.camera_hfov_deg = args.hfov
    if not profile.measured:
        print(f"note: '{profile.key}' numbers are not measured on the car yet", file=sys.stderr)
    return cfg


def _say(e):
    print(f"[{e.t_start:6.1f}s] {e.severity.value:6s} {e.type.value:20s} {e.message}", flush=True)


def _cue(c):
    print(f"[{c.t:6.1f}s] {c.kind:8s} {c.text}", flush=True)


def _finish(rep, out_dir):
    print(f"\n{rep.verdict} · {len(rep.fails)} fail · {len(rep.practice)} practice · {rep.duration_s:.1f}s")
    print("not checked yet: " + ", ".join(rep.to_dict()["not_checked"]))
    fb = getattr(rep, "training", None)
    if fb:
        print("\n" + fb["summary"])
        for c in fb["corrections"]:
            print(f"- {c['why']}\n  {c['fix']}")
        nl = fb["next_lesson"]
        print(f"next lesson: stage {nl['stage']} · {nl['title']} · focus: {', '.join(nl['focus'])}")
    print(f"saved: {os.path.join(out_dir, 'report.json')}, lesson.mp4, clips/")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="aistructor", description="AI street-driving instructor for training cars")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--vehicle", default="corolla_2026", choices=list(PROFILES))
        p.add_argument("--lang", default="ar", choices=["ar", "en"])
        p.add_argument("--out-dir", default=None, help="folder for the report, video and clips")
        p.add_argument("--student", help="learner's name; created on first use, and the lesson is added to their record")
        p.add_argument("--type", dest="kind", default="new", choices=["new", "licensed"],
                       help="new learner, or holds a licence from another country (for a new learner record)")
        p.add_argument("--gender", default="male", choices=["male", "female"],
                       help="for a new learner record: a female learner gets a female instructor's voice")
        p.add_argument("--stage", type=int, help="curriculum stage 1-7 (default: the learner's next stage)")
        p.add_argument("--students-dir", default="students")

    s = sub.add_parser("sim", help="simulation: open the upload page in the browser")
    s.add_argument("--port", type=int, default=7860)

    a = sub.add_parser("analyze", help="simulation from recorded videos")
    a.add_argument("video", help="road camera video")
    a.add_argument("--cam", action="append", help=f"another camera as role=video. Roles: {', '.join(ROLES[1:])}")
    a.add_argument("--stride", type=int, default=1, help="analyse every Nth frame")
    a.add_argument("--hfov", type=float, help="override the road camera's field of view, degrees")
    a.add_argument("--voice", action="store_true", help="add the instructor's voice to the lesson video")
    a.add_argument("--route", help="route.json planned by `aistructor route`")
    a.add_argument("--gpx", help="GPS track recorded with the video (.gpx)")
    common(a)

    ct = sub.add_parser("cabin-test", help="try the cabin camera on a webcam: turn your head and watch it")
    ct.add_argument("--cam", default="0", help="camera index or URL (default 0, the laptop camera)")

    lv = sub.add_parser("live", help="official mode: live cameras in the car (q to finish the lesson)")
    lv.add_argument("--cam", action="append", required=True,
                    help="camera as role=index or role=url, e.g. road=0 or right_rear=rtsp://...")
    lv.add_argument("--no-window", action="store_true", help="do not show the live view")
    lv.add_argument("--no-voice", action="store_true", help="text only, no spoken instructor")
    lv.add_argument("--talk", action="store_true",
                    help="the learner can talk to the instructor (microphone, faster-whisper and Ollama on the kit)")
    lv.add_argument("--route", help="route.json planned by `aistructor route`")
    lv.add_argument("--gps", help="GPS receiver port, e.g. COM3 or /dev/ttyUSB0")

    rt = sub.add_parser("route", help="the instructor plans the lesson route")
    rt.add_argument("--start", required=True, help="lat,lon of the meeting point, e.g. 24.2075,55.7447")
    rt.add_argument("--end", help="lat,lon where the learner gets out; leave out to come back to the meeting point")
    rt.add_argument("--stage", type=int, default=6, help="curriculum stage 1-7 the route trains")
    rt.add_argument("--minutes", type=float, default=40)
    rt.add_argument("--radius", type=int, default=2500, help="map radius around the meeting point, metres")
    rt.add_argument("--out", default="route.json")
    rt.add_argument("--lang", default="ar", choices=["ar", "en"])
    rt.add_argument("--seed", type=int)

    vt = sub.add_parser("voice-test", help="hear the instructor's voice")
    vt.add_argument("--lang", default="ar", choices=["ar", "en"])
    vt.add_argument("--gender", default="male", choices=["male", "female"])
    vt.add_argument("--name", help="a learner's name to greet, e.g. سالم")
    tk = sub.add_parser("talk-test", help="talk with the instructor at the desk: speak, and it answers (Ctrl+C to stop)")
    tk.add_argument("--gender", default="male", choices=["male", "female"])
    tk.add_argument("--name", help="the learner's name")
    tk.add_argument("--type", dest="typed", action="store_true", help="type instead of speaking (no microphone)")
    vp = sub.add_parser("voice-prepare", help="make every fixed sentence once, so the car needs no internet")
    vp.add_argument("--lang", default="ar", choices=["ar", "en"])
    vp.add_argument("--gender", default="male", choices=["male", "female"])
    sl = sub.add_parser("students", help="list learners and where each one is")
    sl.add_argument("--students-dir", default="students")
    sl.add_argument("--lang", default="ar", choices=["ar", "en"])
    common(lv)

    args = ap.parse_args(argv)
    from .session import run_session

    if args.cmd == "voice-test":
        import time as _t

        from . import speech
        from .voice import play, synth
        female = args.gender == "female"
        text = (speech.greeting("roundabouts", args.name, female) if args.lang == "ar" else
                "Hello, I am your instructor. Careful, you are drifting out of your lane.")
        t0 = _t.time()
        path = synth(text, args.lang, gender=args.gender)
        print(f"made in {_t.time() - t0:.1f} s")
        if path:
            play(path)
            print("ok:", path)
        return 0 if path else 1

    if args.cmd == "talk-test":
        import time as _t

        from . import speech
        from .talk import Brain, Conversation
        from .voice import Speaker
        female = args.gender == "female"
        spk = Speaker("ar", gender=args.gender)
        chat = Conversation(spk, Brain(args.name, female), female, listen=not args.typed)
        chat.ctx = {"stage": "الدوّارات", "minutes": 12, "speed_kmh": 40,
                    "mistakes": ["لم تنظر في المرآة وتلتفت إلى النقطة العمياء قبل التحرّك"]}
        spk.say(speech.greeting("roundabouts", args.name, female))
        chat.start()
        print("loading the ears... then talk (Ctrl+C to stop)" if not args.typed else "type and press Enter (Ctrl+C to stop)")
        last = 0
        try:
            while True:
                if args.typed:
                    chat.heard(input("> "))
                _t.sleep(0.2)
                for t, who, text in chat.log[last:]:  # show the conversation (Arabic may look broken in cmd)
                    print(f"{'you' if who == 'learner' else 'instructor'}: {text}", flush=True)
                last = len(chat.log)
        except KeyboardInterrupt:
            chat.stop()
        return 0

    if args.cmd == "voice-prepare":
        from .voice import prepare
        ok, n = prepare(args.lang, args.gender)
        print(f"ready offline: {ok} of {n} sentences")
        return 0 if ok == n else 1

    if args.cmd == "route":
        from .navigation import plan, route_map_html
        from .navigation.osm import load_graph
        from .training import stage
        from .navigation import lesson_area
        a = tuple(float(v) for v in args.start.split(","))
        b = tuple(float(v) for v in args.end.split(",")) if args.end else None
        st = stage(args.stage)
        g = load_graph(*lesson_area(a, b, args.radius))
        r = plan(g, a, st.key, args.minutes, args.seed, end=b)
        if r.too_long:
            print(f"note: the drop-off point is about {r.minutes:.0f} min away, more than the {args.minutes:.0f} min lesson")
        r.save(args.out)
        html = os.path.splitext(args.out)[0] + ".html"
        with open(html, "w", encoding="utf-8") as f:
            f.write(route_map_html(r))
        # the Windows console cannot join or right-align Arabic letters: the steps print in English here,
        # and in Arabic on the map page
        print(f"{st.en}: {r.length_m / 1000:.1f} km, about {r.minutes:.0f} of {args.minutes:.0f} min, "
              f"{r.roundabouts} roundabouts, {r.signals} traffic lights, "
              f"{'back to the meeting point' if r.loop else 'ends at the drop-off point'}")
        for k, m in enumerate(r.maneuvers, 1):
            print(f"{k:2d}. {m.text('en')}")
        print(f"saved: {args.out}, {html} (open the map for the steps in Arabic)")
        if os.name == "nt":
            os.startfile(os.path.abspath(html))
        return 0

    if args.cmd == "students":
        from .training import StudentStore, stage
        for s in StudentStore(args.students_dir).list():
            r = s.readiness(args.lang)
            st = stage(s.stage)
            print(f"{s.name:24s} {s.kind:9s} lessons {len(s.lessons):2d}  hours {s.hours:5.2f}  "
                  f"next: {st.number} {st.ar if args.lang == 'ar' else st.en}  "
                  f"{'READY' if r['ready'] else 'not ready'}")
        return 0

    if args.cmd == "cabin-test":
        from .cabin_test import run
        run(parse_source(args.cam))
        return 0

    if args.cmd == "sim":
        from .sim import main as sim_main
        sim_main(port=args.port)
        return 0

    out_dir = args.out_dir or os.path.join("lessons", time.strftime("%Y%m%d-%H%M%S"))
    store = student = None
    if args.student:
        from .training import StudentStore
        store = StudentStore(args.students_dir)
        student = store.get(store.make_id(args.student)) or store.create(args.student, args.kind, args.gender)
    route = gps = None
    if getattr(args, "route", None):
        from .navigation import Route
        route = Route.load(args.route)
    if getattr(args, "gpx", None):
        from .navigation import GpxTrack
        gps = GpxTrack(args.gpx)
    if getattr(args, "gps", None):
        from .navigation import NmeaGps
        gps = NmeaGps(args.gps)
    kw = dict(stage=args.stage, student=student, store=store, on_event=_say, on_cue=_cue, route=route, gps=gps)
    if args.cmd == "analyze":
        sources = {"road": args.video, **_cams(args.cam)}
        rep = run_session(sources, _config(args), out_dir=out_dir, stride=args.stride, voice=args.voice, **kw)
    else:
        sources = _cams(args.cam)
        print("lesson started. press q in the window to finish.", flush=True)
        rep = run_session(sources, _config(args), out_dir=out_dir, live=True,
                          show=not args.no_window, voice=not args.no_voice, talk=args.talk, **kw)
    _finish(rep, out_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
