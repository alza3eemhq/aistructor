"""Talking with the instructor: the parts that do not need a microphone, a GPU or a model."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import numpy as np

from aistructor.talk import Brain, Conversation, Utterances, clean, context_text
from aistructor.voice import sentences


def test_an_utterance_is_cut_out_of_road_noise():
    rng = np.random.default_rng(0)
    cut = Utterances()
    n = cut.frame
    noise = [rng.normal(0, 0.003, n) for _ in range(40)]
    t = np.arange(n) / 16000
    speech = [0.2 * np.sin(2 * np.pi * 180 * t) + rng.normal(0, 0.003, n) for _ in range(50)]  # 1.5 s
    got = [cut.feed(f) for f in noise + speech + noise]
    said = [g for g in got if g is not None]
    assert len(said) == 1
    assert 1.4 <= len(said[0]) / 16000 <= 2.4  # the speech, a little before and the silence after


def test_replies_are_cleaned_for_speaking():
    raw = "<think>hmm</think>**زين** سؤالك. لازم تشوف المراية. وبعدين تلتفت. وبعدين تحوّل."
    assert clean(raw) == "زين سؤالك. لازم تشوف المراية."


def test_long_replies_are_spoken_sentence_by_sentence():
    parts = sentences("زين. لازم تشوف المراية قبل لا تحوّل، وبعدين تلتفت على النقطة العميا. "
                      "وإذا في سيارة في النقطة العميا لا تحوّل أبد. تمام؟")
    assert parts == ["زين. لازم تشوف المراية قبل لا تحوّل، وبعدين تلتفت على النقطة العميا.",
                     "وإذا في سيارة في النقطة العميا لا تحوّل أبد. تمام؟"]  # commas stay, short bits join


class FakeSpeaker:
    def __init__(self):
        self.said, self.speaking = [], threading.Event()

    def say(self, text, urgent=False):
        self.said.append(text)


class FakeBrain:
    def __init__(self):
        self.asked = []

    def answer(self, heard, ctx):
        self.asked.append((heard, ctx.get("busy")))
        return "لأنك ما شفت المراية قبل لا تحوّل."


def _wait(cond, s=2.0):
    end = time.time() + s
    while time.time() < end and not cond():
        time.sleep(0.01)


def test_a_question_waits_while_the_road_is_busy():
    spk, brain = FakeSpeaker(), FakeBrain()
    chat = Conversation(spk, brain, listen=False)
    chat.update({"t": 10, "busy": True})
    chat.heard("ليش قلت لي غلط؟")
    assert spk.said == ["لحظة، خلّنا نخلص هني وبعدين أرد عليك."] and not brain.asked
    chat.update({"t": 15, "busy": False})  # out of the roundabout
    _wait(lambda: len(spk.said) == 2)
    assert brain.asked == [("ليش قلت لي غلط؟", False)]
    assert spk.said[1] == "لأنك ما شفت المراية قبل لا تحوّل."
    assert [w for _, w, _ in chat.log] == ["learner", "instructor"]


class _Ollama(BaseHTTPRequestHandler):
    got = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        _Ollama.got.append(body)
        out = json.dumps({"message": {"role": "assistant", "content": "زين، سؤال حلو. الأولوية للي داخل الدوّار."}})
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(out.encode())

    def log_message(self, *a):
        pass


def test_the_brain_is_told_the_lesson_and_speaks_to_a_female_learner_as_one():
    srv = HTTPServer(("127.0.0.1", 0), _Ollama)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    brain = Brain("مريم", female=True, model="test", host=f"http://127.0.0.1:{srv.server_port}")
    reply = brain.answer("منو له الأولوية؟", {"stage": "الدوّارات", "next": "عند الدوّار خذ المخرج الثاني"})
    srv.shutdown()
    body = _Ollama.got[-1]
    assert reply == "زين، سؤال حلو. الأولوية للي داخل الدوّار."
    assert body["model"] == "test" and body["stream"] is False
    assert "مدرّبة" in body["messages"][0]["content"] and "مريم" in body["messages"][0]["content"]
    assert "المخرج الثاني" in body["messages"][1]["content"]
    assert body["messages"][-1] == {"role": "user", "content": "منو له الأولوية؟"}
    assert len(brain.history) == 2


def test_context_lists_what_matters():
    c = context_text({"stage": "الدوّارات", "minutes": 12.4, "speed_kmh": 41, "mistakes": ["أ", "ب"]})
    assert "الدوّارات" in c and "12" in c and "41" in c and c.count("غلطة") == 2


def test_a_correction_cuts_the_chat_off(monkeypatch):
    import aistructor.voice as v
    played = []

    def fake_play(path, stop=None):
        played.append(path)
        end = time.time() + (2.0 if path.startswith("chat") else 0.05)
        while time.time() < end:
            if stop is not None and stop.is_set():
                played[-1] += " (cut)"
                return
            time.sleep(0.01)

    monkeypatch.setattr(v, "synth", lambda text, *a, **k: ("chat " if "دوّار" in text else "fix ") + text)
    monkeypatch.setattr(v, "play", fake_play)
    spk = v.Speaker("ar")
    spk.say("الأولوية للي داخل الدوّار دايمًا، فعطه الطريق. وبعدين اختار الحارة على حسب المخرج والأسهم في الدوّار.")
    _wait(lambda: spk.speaking.is_set())
    spk.say("رجّع حارتك! إنت على الخط", urgent=True)
    _wait(lambda: not spk.busy(), 3)
    assert played[0].endswith("(cut)") and played[1].startswith("fix")
    assert len(played) == 2  # the rest of the chat was dropped
