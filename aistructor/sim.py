"""Simulation mode: an instructor's lesson from a recorded front-camera video.

    aistructor sim

opens a page in the browser. Pick or add the learner, upload the lesson, and
get the lesson result, what went well, every mistake with how to fix it, the
plan for the next lesson, and the learner's progress toward the test.
The other cameras of the kit are used in the official mode in the car.
"""
from __future__ import annotations

import json
import os
import tempfile
import time
from html import escape

from .config import CoachConfig
from .session import run_session
from .training import LEARNER_TYPES, SKILLS, STAGES, StudentStore
from .vehicle import PROFILES, get_profile

TITLE = "AIstructor · simulation"
NEW = "+ New learner"
AUTO = "Learner's next stage"
GREEN, RED, AMBER = "#3FD35E", "#E5484D", "#F5A524"


def _bar(v: float) -> str:
    pct = int(round(v * 100))
    color = GREEN if v >= 0.8 else (AMBER if v >= 0.5 else RED)
    return (f"<div style='background:#3333;border-radius:6px;height:8px;width:100%'>"
            f"<div style='background:{color};width:{pct}%;height:8px;border-radius:6px'></div></div>")


def render(data: dict, lang: str) -> str:
    ar = lang == "ar"
    T = (lambda a, e: a if ar else e)
    tr = data["training"]
    ok = data["ready"]
    color = GREEN if ok else RED
    mins, secs = divmod(int(round(data["duration_s"])), 60)
    h = [f"<div dir='{'rtl' if ar else 'ltr'}' style='font-size:16px;line-height:1.7;text-align:{'right' if ar else 'left'}'>"]

    st = data.get("student")
    if st:
        r = st["readiness"]
        rc = GREEN if r["ready"] else AMBER
        h.append(f"<div style='border:2px solid {rc};border-radius:12px;padding:12px 16px;margin-bottom:12px'>"
                 f"<div style='font-size:20px;font-weight:600'>{escape(st['name'])} · "
                 f"<span style='color:{rc}'>{T('جاهز للفحص الحقيقي', 'Ready for the real test') if r['ready'] else T('غير جاهز للفحص بعد', 'Not ready for the test yet')}</span></div>"
                 f"<div style='opacity:.75'>{T('ساعات الشارع', 'Street hours')}: <span dir='ltr'>{st['hours']:g}</span></div>")
        if r["missing"]:
            h.append("<ul style='margin:6px 0 0;padding-inline-start:20px;opacity:.85'>" +
                     "".join(f"<li>{escape(x)}</li>" for x in r["missing"][:4]) + "</ul>")
        h.append("</div>")

    h.append(f"<div style='border:2px solid {color};border-radius:12px;padding:12px 16px'>"
             f"<div style='font-size:24px;font-weight:600;color:{color}'>{'✅' if ok else '❌'} {escape(data['verdict'])}</div>"
             f"<div style='opacity:.75'>{escape(tr['stage']['title'])} · {T('مدة الحصة', 'Lesson length')}: "
             f"<span dir='ltr'>{mins}:{secs:02d}</span></div>"
             f"<div style='margin-top:6px'>{escape(tr['summary'])}</div></div>")

    if tr["praise"]:
        h.append(f"<h3 style='margin:16px 0 4px;color:{GREEN}'>{T('أحسنت', 'Done well')} ({len(tr['praise'])})</h3><ul style='margin:0;padding-inline-start:20px'>" +
                 "".join(f"<li>{escape(x)}</li>" for x in dict.fromkeys(tr["praise"])) + "</ul>")

    h.append(f"<h3 style='margin:16px 0 4px'>{T('ما يجب تصحيحه', 'What to fix')} ({len(tr['corrections'])})</h3>")
    if tr["corrections"]:
        for c in tr["corrections"]:
            tone = RED if c["fails_test"] else AMBER
            tag = T("يؤدّي إلى الرسوب", "fails the test") if c["fails_test"] else T("يحتاج إلى تدريب", "practise")
            h.append(f"<div style='border-inline-start:4px solid {tone};padding:4px 12px;margin:8px 0'>"
                     f"<div><b style='color:{tone}'>{tag}</b> · <span dir='ltr'>×{c['times']}</span></div>"
                     f"<div>{escape(c['why'])}</div><div style='opacity:.85'>💡 {escape(c['fix'])}</div></div>")
    else:
        h.append(f"<div style='opacity:.7'>{T('لا يوجد', 'Nothing')}</div>")

    nl = tr["next_lesson"]
    h.append(f"<h3 style='margin:16px 0 4px'>{T('الحصة القادمة', 'Next lesson')}</h3>"
             f"<div><b>{T('المرحلة', 'Stage')} <span dir='ltr'>{nl['stage']}</span>: {escape(nl['title'])}</b></div>"
             f"<div style='opacity:.85'>{T('التركيز على', 'Focus on')}: {escape('، '.join(nl['focus']) if ar else ', '.join(nl['focus']))}</div>"
             f"<div style='opacity:.75'>{escape(nl['briefing'])}</div>")

    if st and st.get("mastery"):
        h.append(f"<h3 style='margin:16px 0 4px'>{T('إتقان المهارات', 'Skills')}</h3><table style='width:100%'>")
        for k, v in st["mastery"].items():
            name = SKILLS[k].ar if ar else SKILLS[k].en
            h.append(f"<tr><td style='width:45%;padding:2px 0'>{escape(name)}</td><td>{_bar(v)}</td></tr>")
        h.append("</table>")

    nc = data.get("not_checked") or []
    if nc:
        h.append(f"<h3 style='margin:16px 0 4px;opacity:.8'>{T('لم يُفحص في هذه الحصة', 'Not checked in this lesson')}</h3>"
                 f"<div style='opacity:.75'>{escape(('، ' if ar else ', ').join(nc))}</div>")
    h.append("</div>")
    return "".join(h)


def build_app(students_dir: str = "students"):
    import gradio as gr

    store = StudentStore(students_dir)

    def names():
        return [NEW] + [f"{s.name} · {s.id}" for s in store.list()]

    def analyze(lang, vehicle, stride, who, new_name, kind, stage_pick, roundabouts_ok, voice, road,
                progress=gr.Progress()):
        if not road:
            raise gr.Error("Add the front camera video first.")
        student = None
        if who == NEW:
            if new_name.strip():
                student = store.create(new_name.strip(), kind)
        elif who:
            student = store.get(who.split(" · ")[-1])
        stage = None if stage_pick == AUTO else int(stage_pick.split(".")[0])
        out_dir = os.path.join(tempfile.gettempdir(), "aistructor", time.strftime("%Y%m%d-%H%M%S"))
        cfg = get_profile(vehicle).apply(CoachConfig(language=lang))
        progress(0, desc="Analysing the lesson")
        run_session({"road": road}, cfg, out_dir=out_dir, stride=int(stride), stage=stage, student=student,
                    store=store, instructor_marks=["roundabouts"] if roundabouts_ok else [], voice=voice,
                    on_progress=lambda f: progress(f * 0.85, desc="Analysing the lesson"))
        progress(0.95, desc="Writing the feedback")
        with open(os.path.join(out_dir, "report.json"), encoding="utf-8") as f:
            data = json.load(f)
        clips = [os.path.join(out_dir, e["clip"]) for g in ("fails", "practice") for e in data[g] if e.get("clip")]
        return (render(data, lang), os.path.join(out_dir, "lesson.mp4"), clips or None,
                os.path.join(out_dir, "report.json"), gr.update(choices=names()))

    stage_choices = [AUTO] + [f"{s.number}. {s.en} · {s.ar}" for s in STAGES]
    with gr.Blocks(title=TITLE, analytics_enabled=False) as app:
        gr.Markdown(f"# 🐸 {TITLE}\nAn instructor's lesson from the front camera: feedback, fixes and the next lesson.")
        with gr.Row():
            who = gr.Dropdown(names(), value=NEW, label="Learner")
            new_name = gr.Textbox(label="New learner's name")
            kind = gr.Radio([(LEARNER_TYPES[k][1], k) for k in LEARNER_TYPES], value="new", label="Learner type")
        with gr.Row():
            stage_pick = gr.Dropdown(stage_choices, value=AUTO, label="Lesson stage")
            roundabouts_ok = gr.Checkbox(label="Instructor confirms roundabouts were done right in this lesson")
        with gr.Row():
            lang = gr.Radio([("العربية", "ar"), ("English", "en")], value="en", label="Feedback language")
            vehicle = gr.Dropdown(list(PROFILES), value="corolla_2026", label="Vehicle")
            stride = gr.Slider(1, 4, value=2, step=1, label="Speed (analyse every Nth frame)")
            voice = gr.Checkbox(value=True, label="Add the instructor's voice to the video")
        road = gr.Video(label="Front camera", sources=["upload"], height=320)
        go = gr.Button("Run the lesson", variant="primary")
        with gr.Row():
            result = gr.HTML()
            video = gr.Video(label="Lesson, as the instructor saw it")
        clips = gr.Gallery(label="A clip for every mistake", columns=3)
        report = gr.File(label="report.json")
        go.click(analyze, [lang, vehicle, stride, who, new_name, kind, stage_pick, roundabouts_ok, voice, road],
                 [result, video, clips, report, who])
    return app


def main(port: int = 7860, open_browser: bool = True, students_dir: str = "students") -> None:
    build_app(students_dir).launch(server_port=port, inbrowser=open_browser)
