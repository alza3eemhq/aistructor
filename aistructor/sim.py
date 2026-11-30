"""Simulation mode: upload a recorded video from the front (road) camera and get the lesson report.

    aistructor sim

opens a page in the browser. The other cameras of the kit are used in the
official mode in the car.
"""
from __future__ import annotations

import os
import tempfile
import time

from .config import CoachConfig
from .session import run_session
from .vehicle import PROFILES, get_profile

TITLE = "AIstructor · simulation"


CAMERA_AR = {"road": "الأمامية", "cabin": "السائق", "rear": "الخلفية", "left_front": "اليسرى الأمامية",
             "left_rear": "اليسرى الخلفية", "right_front": "اليمنى الأمامية", "right_rear": "اليمنى الخلفية"}


def _summary(report, data: dict, lang: str) -> str:
    """The lesson result as an HTML card, right-to-left for Arabic."""
    from html import escape

    ar = lang == "ar"
    ok = report.ready
    color = "#3FD35E" if ok else "#E5484D"
    mins, secs = divmod(int(round(report.duration_s)), 60)
    dur = f"{mins}:{secs:02d}"
    cams = [CAMERA_AR.get(c, c) if ar else c for c in data["cameras"]]

    def section(title, items, tone):
        if items:
            rows = "".join(
                f"<li style='margin:6px 0'><span style='opacity:.6;font-family:monospace' dir='ltr'>"
                f"{e['t_start']:.1f}s</span> &nbsp;{escape(e['message'])}</li>" for e in items)
        else:
            rows = f"<li style='opacity:.6'>{'لا يوجد' if ar else 'None'}</li>"
        return (f"<h3 style='margin:18px 0 6px;color:{tone}'>{title} ({len(items)})</h3>"
                f"<ul style='margin:0;padding-inline-start:20px'>{rows}</ul>")

    html = [f"<div dir='{'rtl' if ar else 'ltr'}' style='font-size:16px;line-height:1.7;"
            f"text-align:{'right' if ar else 'left'}'>",
            f"<div style='border:2px solid {color};border-radius:12px;padding:14px 18px'>"
            f"<div style='font-size:26px;font-weight:600;color:{color}'>{'✅' if ok else '❌'} {escape(report.verdict)}</div>"
            f"<div style='opacity:.75'>{'مدة الحصة' if ar else 'Lesson length'}: <span dir='ltr'>{dur}</span>"
            f" &nbsp;·&nbsp; {'الكاميرات' if ar else 'Cameras'}: {escape('، '.join(cams) if ar else ', '.join(cams))}</div></div>",
            section("أخطاء تؤدّي إلى الرسوب" if ar else "Mistakes that fail the test", data["fails"], "#E5484D"),
            section("مهارات تحتاج إلى تدريب" if ar else "Practise before the test", data["practice"], "#F5A524"),
            f"<h3 style='margin:18px 0 6px;opacity:.8'>{'لم يُفحص في هذه الحصة' if ar else 'Not checked in this lesson'}</h3>",
            f"<div style='opacity:.75'>{escape(('، ' if ar else ', ').join(data['not_checked']))}"
            f"<br><small>{'يتطلّب فحصها كاميرا السائق داخل السيارة' if ar else 'These need the cabin camera in the car'}</small></div>",
            "</div>"]
    return "".join(html)


def build_app():
    import json

    import gradio as gr

    def analyze(lang, vehicle, stride, road, progress=gr.Progress()):
        if not road:
            raise gr.Error("Add the front camera video first.")
        sources = {"road": road}
        out_dir = os.path.join(tempfile.gettempdir(), "aistructor", time.strftime("%Y%m%d-%H%M%S"))
        cfg = get_profile(vehicle).apply(CoachConfig(language=lang))
        progress(0, desc="Analysing the lesson")
        report = run_session(sources, cfg, out_dir=out_dir, stride=int(stride),
                             on_progress=lambda f: progress(f * 0.9, desc="Analysing the lesson"))
        progress(0.95, desc="Cutting a clip for every mistake")
        with open(os.path.join(out_dir, "report.json"), encoding="utf-8") as f:
            data = json.load(f)
        clips = [os.path.join(out_dir, e["clip"]) for g in ("fails", "practice") for e in data[g] if e.get("clip")]
        return (_summary(report, data, lang), os.path.join(out_dir, "lesson.mp4"),
                clips or None, os.path.join(out_dir, "report.json"))

    with gr.Blocks(title=TITLE, analytics_enabled=False) as app:
        gr.Markdown(f"# 🐸 {TITLE}\nUpload the lesson from the front camera.")
        with gr.Row():
            lang = gr.Radio([("العربية", "ar"), ("English", "en")], value="en", label="Report language")
            vehicle = gr.Dropdown(list(PROFILES), value="corolla_2026", label="Vehicle")
            stride = gr.Slider(1, 4, value=2, step=1, label="Speed (analyse every Nth frame)")
        road = gr.Video(label="Front camera", sources=["upload"], height=360)
        go = gr.Button("Analyse the lesson", variant="primary")
        with gr.Row():
            summary = gr.HTML()
            video = gr.Video(label="Lesson, as the coach saw it")
        clips = gr.Gallery(label="A clip for every mistake", columns=3)
        report = gr.File(label="report.json")
        go.click(analyze, [lang, vehicle, stride, road], [summary, video, clips, report])
    return app


def main(port: int = 7860, open_browser: bool = True) -> None:
    build_app().launch(server_port=port, inbrowser=open_browser)
