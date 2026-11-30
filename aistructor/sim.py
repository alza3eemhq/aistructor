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
        h.append(f"<h3 style='margin:16px 0 4px'>{T('مستوى المهارات عبر الحصص', 'Skill levels across lessons')}</h3><table style='width:100%;border:none;border-collapse:collapse'>")
        for k, v in st["mastery"].items():
            name = SKILLS[k].ar if ar else SKILLS[k].en
            h.append(f"<tr><td style='width:45%;padding:4px 0;border:none'>{escape(name)}</td>"
                     f"<td style='border:none;padding:4px 8px'>{_bar(v)}</td>"
                     f"<td style='width:48px;text-align:center;border:none' dir='ltr'>{int(round(v * 100))}%</td></tr>")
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

    def plan_route(start, end, stage_pick_r, minutes):
        from .navigation import lesson_area, plan, route_map_html
        from .navigation.osm import load_graph

        def point(text, what):
            try:
                lat, lon = (float(v) for v in text.replace(" ", "").split(","))
                return lat, lon
            except ValueError:
                raise gr.Error(f"{what} as lat,lon, e.g. 24.2075,55.7447")
        a = point(start, "Meeting point")
        b = point(end, "Drop-off point") if end and end.strip() else None
        st = STAGES[int(stage_pick_r.split(".")[0]) - 1]
        try:
            g = load_graph(*lesson_area(a, b))
        except Exception as e:
            raise gr.Error(f"Could not get the map ({type(e).__name__}). Check the internet connection.")
        r = plan(g, a, st.key, float(minutes), end=b)
        out = os.path.join(tempfile.gettempdir(), "aistructor", "routes")
        os.makedirs(out, exist_ok=True)
        path = os.path.join(out, f"route_{st.key}_{time.strftime('%H%M%S')}.json")
        r.save(path)
        import base64
        html = base64.b64encode(route_map_html(r).encode("utf-8")).decode()
        steps = "".join(f"<li>{escape(x.text('ar'))}</li>" for x in r.maneuvers)
        where = "يعود إلى نقطة الالتقاء" if r.loop else "ينتهي عند مكان النزول"
        warn = (f"<div style='color:{AMBER};margin-top:6px'>مكان النزول بعيد: أقصر طريق إليه يستغرق حوالي "
                f"<span dir='ltr'>{r.minutes:.0f}</span> دقيقة، أكثر من مدّة الحصة.</div>" if r.too_long else "")
        info = (f"<div dir='rtl' style='text-align:right'><b>{escape(st.ar)}</b> · {where}<br>"
                f"<span dir='ltr'>{r.length_m / 1000:.1f}</span> كم · حوالي <span dir='ltr'>{r.minutes:.0f}</span> "
                f"دقيقة من <span dir='ltr'>{float(minutes):.0f}</span> · دوّارات <span dir='ltr'>{r.roundabouts}</span>"
                f" · إشارات <span dir='ltr'>{r.signals}</span>{warn}"
                f"<ol style='margin-top:8px'>{steps}</ol></div>")
        frame = (f"<iframe src='data:text/html;base64,{html}' "
                 "style='width:100%;height:460px;border:0;border-radius:12px'></iframe>")
        return frame, info, path

    def analyze(lang, vehicle, stride, who, new_name, kind, gender, stage_pick, roundabouts_ok, voice, road,
                route_file=None, gpx_file=None, progress=gr.Progress()):
        if not road:
            raise gr.Error("Add the front camera video first.")
        student = None
        if who == NEW:
            if new_name.strip():
                student = store.create(new_name.strip(), kind, gender)
        elif who:
            student = store.get(who.split(" · ")[-1])
        stage = None if stage_pick == AUTO else int(stage_pick.split(".")[0])
        out_dir = os.path.join(tempfile.gettempdir(), "aistructor", time.strftime("%Y%m%d-%H%M%S"))
        cfg = get_profile(vehicle).apply(CoachConfig(language=lang))
        progress(0, desc="Analysing the lesson")
        route = gps = None
        if route_file:
            from .navigation import Route
            route = Route.load(route_file if isinstance(route_file, str) else route_file.name)
        if gpx_file:
            from .navigation import GpxTrack
            gps = GpxTrack(gpx_file if isinstance(gpx_file, str) else gpx_file.name)
        run_session({"road": road}, cfg, out_dir=out_dir, stride=int(stride), stage=stage, student=student,
                    route=route, gps=gps,
                    store=store, instructor_marks=["roundabouts"] if roundabouts_ok else [], voice=voice,
                    on_progress=lambda f: progress(f * 0.85, desc="Analysing the lesson"))
        progress(0.95, desc="Writing the feedback")
        with open(os.path.join(out_dir, "report.json"), encoding="utf-8") as f:
            data = json.load(f)
        clips = [os.path.join(out_dir, e["clip"]) for g in ("fails", "practice") for e in data[g] if e.get("clip")]
        return (render(data, lang), os.path.join(out_dir, "lesson.mp4"), clips or None,
                os.path.join(out_dir, "report.json"), gr.update(choices=names()))

    stage_choices = [AUTO] + [f"{s.number}. {s.en} · {s.ar}" for s in STAGES]
    theme = gr.themes.Base(primary_hue=gr.themes.colors.green, neutral_hue=gr.themes.colors.zinc,
                           radius_size=gr.themes.sizes.radius_lg,
                           font=[gr.themes.GoogleFont("IBM Plex Sans Arabic"), "system-ui", "sans-serif"])
    with gr.Blocks(title=TITLE, analytics_enabled=False, theme=theme, css=CSS) as app:
        gr.HTML("<div class='hero'><div class='logo'>🐸</div><div><div class='t1'>AIstructor</div>"
                "<div class='t2'>AI street-driving instructor · simulation</div></div></div>")
        with gr.Row(equal_height=False):
            with gr.Column(scale=4, elem_classes="card"):
                gr.Markdown("### Lesson")
                who = gr.Dropdown(names(), value=NEW, label="Learner")
                new_name = gr.Textbox(label="New learner's name", placeholder="e.g. Ahmed Saeed")
                kind = gr.Radio([(LEARNER_TYPES[k][1], k) for k in LEARNER_TYPES], value="new", label="Learner type")
                gender = gr.Radio([("Male: male instructor", "male"), ("Female: female instructor", "female")],
                                  value="male", label="Learner")
                stage_pick = gr.Dropdown(stage_choices, value=AUTO, label="Lesson stage")
                road = gr.Video(label="Front camera video", sources=["upload"], height=240)
                with gr.Accordion("Options", open=False):
                    lang = gr.Radio([("العربية", "ar"), ("English", "en")], value="en", label="Feedback language")
                    vehicle = gr.Dropdown(list(PROFILES), value="corolla_2026", label="Vehicle")
                    stride = gr.Slider(1, 4, value=2, step=1, label="Speed (analyse every Nth frame)")
                    voice = gr.Checkbox(value=True, label="Add the instructor's voice to the video")
                    roundabouts_ok = gr.Checkbox(label="Instructor confirms roundabouts were done right")
                    route_file = gr.File(label="Planned route (route.json)", file_types=[".json"])
                    gpx_file = gr.File(label="GPS track recorded with the video (.gpx)", file_types=[".gpx"])
                go = gr.Button("Run the lesson", variant="primary", size="lg")
            with gr.Column(scale=6, elem_classes="card"):
                gr.Markdown("### Result")
                result = gr.HTML("<div class='empty'>Upload a lesson video and press <b>Run the lesson</b>.</div>")
                with gr.Tabs():
                    with gr.Tab("Lesson video"):
                        video = gr.Video(label=None, show_label=False, height=360)
                    with gr.Tab("Mistake clips"):
                        clips = gr.Gallery(show_label=False, columns=3, height=360)
                    with gr.Tab("Report file"):
                        report = gr.File(show_label=False)
        with gr.Accordion("Plan the lesson: meeting point, drop-off point and length", open=False, elem_classes="card"):
            with gr.Row():
                start = gr.Textbox(label="Meeting point (lat,lon)", value="24.2075,55.7447")
                end = gr.Textbox(label="Drop-off point (lat,lon), empty = back to the meeting point", value="")
                stage_r = gr.Dropdown([c for c in stage_choices if c != AUTO], value=stage_choices[5],
                                      label="Stage the route trains")
                minutes = gr.Slider(15, 90, value=60, step=5, label="Lesson length (minutes)")
            plan_btn = gr.Button("Plan the route", variant="primary")
            with gr.Row():
                route_map = gr.HTML()
                route_info = gr.HTML()
            route_out = gr.File(label="route.json")
            plan_btn.click(plan_route, [start, end, stage_r, minutes], [route_map, route_info, route_out])
        kw = dict(fn=analyze, inputs=[lang, vehicle, stride, who, new_name, kind, gender, stage_pick, roundabouts_ok, voice, road,
                                      route_file, gpx_file],
                  outputs=[result, video, clips, report, who])
        try:  # newer Gradio: one progress bar, on the result only
            go.click(show_progress_on=[result], **kw)
        except TypeError:
            go.click(**kw)
    return app


CSS = """
.gradio-container {max-width: 1280px !important; margin: auto}
.hero {display:flex; gap:14px; align-items:center; padding:18px 6px 8px}
.hero .logo {font-size:40px}
.hero .t1 {font-size:28px; font-weight:700; letter-spacing:.5px}
.hero .t2 {opacity:.65}
.card {border:1px solid var(--border-color-primary); border-radius:16px; padding:16px !important;
       background: var(--background-fill-secondary)}
.empty {opacity:.6; padding:40px 8px; text-align:center}
footer {display:none !important}
"""


def main(port: int = 7860, open_browser: bool = True, students_dir: str = "students") -> None:
    app = build_app(students_dir)
    app.launch(server_port=port, inbrowser=open_browser)
