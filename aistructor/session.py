"""One driving lesson, from any number of cameras, start to finish.

Used by both modes:
- simulation: recorded videos uploaded from the computer
- official: live cameras in the car

Writes into an output folder:
  lesson.mp4      the road camera with what the coach sees, other cameras as tiles
  clips/          a short clip around every mistake
  report.json     ready for the test or not, every mistake, and its clip
"""
from __future__ import annotations

import json
import os
from typing import Callable, Optional

import numpy as np

from .coach import Coach, _to_h264
from .config import CoachConfig
from .report import TripReport
from .rig import CameraRig, Source
from .types import Event

CLIP_BEFORE_S = 3.0
CLIP_AFTER_S = 2.0


def compose(road: np.ndarray, extra: dict[str, np.ndarray]) -> np.ndarray:
    """Road view with the other cameras as small labelled tiles down the right edge."""
    import cv2

    out = road.copy()
    if not extra:
        return out
    h, w = out.shape[:2]
    tw = w // 5
    y = 8
    for role in sorted(extra):
        f = extra[role]
        th = int(f.shape[0] * tw / f.shape[1])
        if y + th > h - 8:
            break
        tile = cv2.resize(f, (tw, th))
        x = w - tw - 8
        out[y:y + th, x:x + tw] = tile
        cv2.rectangle(out, (x, y), (x + tw, y + th), (245, 245, 245), 1)
        cv2.putText(out, role, (x + 4, y + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (245, 245, 245), 1, cv2.LINE_AA)
        y += th + 6
    return out


def run_session(sources: dict[str, Source], config: Optional[CoachConfig] = None, out_dir: str = "lesson",
                live: bool = False, stride: int = 1, show: bool = False,
                on_event: Optional[Callable[[Event], None]] = None,
                on_cue: Optional[Callable] = None,
                stage=None, student=None, store=None, instructor_marks: Optional[list] = None,
                voice: bool = False, route=None, gps=None,
                on_frame: Optional[Callable[[np.ndarray, float], None]] = None,
                on_progress: Optional[Callable[[float], None]] = None,
                max_seconds: Optional[float] = None, talk: bool = False) -> TripReport:
    import cv2

    from .render import draw

    from .training import Trainer, apply_to_student, lesson_feedback
    from .training import stage as get_stage

    os.makedirs(out_dir, exist_ok=True)
    video_path = os.path.join(out_dir, "lesson.mp4")
    coach = Coach(config)
    lang = coach.config.language
    lesson_stage = get_stage(stage if stage is not None else (student.stage if student else 1))
    trainer = Trainer(lesson_stage, lang, config=coach.config)
    trainer.name = student.name if student else None
    female = bool(student and getattr(student, "gender", "male") == "female")
    trainer.female = female
    from . import speech
    quiet = lesson_stage.key == "mock_test"  # like the real examiner: no corrections while driving
    spoken: list = []  # (t, text, urgent) for the voice track
    speaker = None
    if voice and live:  # in the mock test only directions are spoken, like the examiner
        from .voice import Speaker
        speaker = Speaker(lang, gender="female" if female else "male")
    from .navigation import Instructor
    instructor = Instructor(route, lesson_stage.key, lang, coach.config)
    instructor.female = female

    def _cue(c):
        if quiet and c.kind != "command" and c.kind != "brief":
            return
        line = c.say or c.text  # spoken in the Emirati dialect; the written text stays Fusha
        spoken.append((c.t, line, c.kind == "command"))
        if speaker:
            speaker.say(line)
        if on_cue:
            on_cue(c)

    last_event = [-1e9]

    def _event(e):
        last_event[0] = e.t_start
        if not quiet:
            line = (speech.event_line(e, female) if lang == "ar" else None) or e.message
            spoken.append((e.t_start, line, True))
            if speaker:
                speaker.say(line, urgent=True)
        if on_event:
            on_event(e)

    chat = None
    if talk and speaker and not quiet:  # the learner can talk to the instructor (not in the mock test)
        from .talk import Brain, Conversation
        chat = Conversation(speaker, Brain(trainer.name, female), female).start()

    first = trainer.start()
    if first:
        _cue(first)
    writer = None
    with CameraRig(sources, live=live) as rig:
        fps = rig.fps / (1 if live else stride)
        total_s = 0.0 if live else rig.duration_s
        for t, frames in rig.frames(stride):
            if on_progress and total_s:
                on_progress(min(t / total_s, 1.0))
            road = frames.pop("road")
            pos = gps.position(t) if gps else None
            speed = gps.speed_kmh(t) if gps else None
            r = coach.process(road, t, speed_kmh=speed, extra=frames)
            cues, extra_events = instructor.update(r.perception, t, pos,
                                                   coach.head.last_check if coach.head else None)
            for e in extra_events:  # instructions not carried out, and moving off without looking
                coach.engine.history.append(e)
                _event(e)
            for c in cues:
                _cue(c)
            for e in r.started:
                _event(e)
            for cue in trainer.update(r):
                _cue(cue)
            if chat:
                nxt, ahead = instructor.coming_up()
                chat.update({"t": t, "stage": lesson_stage.ar, "minutes": t / 60, "speed_kmh": speed,
                             "next": nxt if ahead is None or ahead < 600 else None,
                             "mistakes": [e.message for e in coach.engine.history[-3:]],
                             "busy": instructor.busy() or t - last_event[0] < 4})
            view = compose(draw(road, r), frames)
            if writer is None:
                h, w = view.shape[:2]
                writer = cv2.VideoWriter(video_path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
            writer.write(view)
            if on_frame:
                on_frame(view, t)
            if show:
                cv2.imshow("AIstructor", view)
                if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                    break
            if max_seconds and t >= max_seconds:
                break
    if chat:
        chat.stop()
    if writer:
        writer.release()
        _to_h264(video_path)
    if show:
        cv2.destroyAllWindows()

    report = coach.report()
    if lang == "ar":  # the instructor says goodbye at the end of the lesson
        bye = speech.goodbye(report.ready, trainer.name, female)
        if speaker:
            speaker.say(bye)
        if voice and writer:
            from .voice import synth, wav_seconds
            path = synth(bye, lang, gender="female" if female else "male")
            spoken.append((max(0.0, report.duration_s - (wav_seconds(path) if path else 6.0) - 0.5), bye, True))
    if writer and voice and spoken:
        from .voice import add_voice_track
        add_voice_track(video_path, spoken, lang, "female" if female else "male")
    clips = cut_clips(video_path, report.events, os.path.join(out_dir, "clips"), report.duration_s)
    data = report.to_dict()
    data["video"] = "lesson.mp4"
    data["cameras"] = list(sources)
    if "cabin" in sources:  # mirror and shoulder checks are checked now; indicators still need the car's signals
        from .messages import NOT_CHECKED
        data["not_checked"] = NOT_CHECKED.get(report.language, NOT_CHECKED["en"])[2:]
    for group in ("fails", "practice"):
        for ev in data[group]:
            ev["clip"] = clips.get((ev["type"], ev["t_start"]))
    cams = list(sources)
    marks = list(instructor_marks or [])
    if any(g["kind"] == "roundabout" for g in instructor.given):  # the route took the learner through roundabouts
        marks.append("roundabouts")
    fb = lesson_feedback(report, lesson_stage, trainer.cues, cams, lang, student, marks)
    data["training"] = fb
    data["instructor"] = instructor.summary()
    if chat:
        data["conversation"] = [{"t": round(t, 1), "who": who, "text": text} for t, who, text in chat.log]
    if student is not None:
        apply_to_student(student, report, fb, cams)
        if store is not None:
            store.save(student)
        data["student"] = {"id": student.id, "name": student.name, "hours": student.hours,
                           "stage": student.stage, "mastery": student.mastery,
                           "readiness": student.readiness(lang)}
    with open(os.path.join(out_dir, "report.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    report.clips = clips
    report.training = fb
    return report


def cut_clips(video: str, events: list[Event], clip_dir: str, duration: float) -> dict:
    """A short H.264 clip around each mistake. Returns {(type, t_start): relative path}."""
    import subprocess

    out = {}
    if not events or not os.path.exists(video):
        return out
    try:
        import imageio_ffmpeg
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return out
    os.makedirs(clip_dir, exist_ok=True)
    for n, e in enumerate(events, 1):
        start = max(0.0, e.t_start - CLIP_BEFORE_S)
        end = min(duration, (e.t_end or e.t_start) + CLIP_AFTER_S)
        name = f"{n:02d}_{e.type.value}.mp4"
        cmd = [ffmpeg, "-v", "error", "-y", "-ss", f"{start:.2f}", "-i", video, "-t", f"{max(end - start, 1):.2f}",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-an",
               os.path.join(clip_dir, name)]
        try:
            subprocess.run(cmd, check=True)
            out[(e.type.value, e.t_start)] = f"clips/{name}"
        except Exception:
            pass
    return out
