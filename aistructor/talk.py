"""Talking with the instructor: the learner speaks, the instructor listens and answers.

Everything runs on the kit, with no internet:
- ears:  the microphone, a simple voice detector, and faster-whisper turning speech into text
- brain: a small language model served by Ollama (https://ollama.com), told what is happening
         in the lesson, answering in a sentence or two in the Emirati dialect
- voice: the instructor's voice (voice.Speaker), one sentence at a time

The language model only talks. It never decides anything about the driving: the
rules, corrections and instructions stay with the instructor's own code, and a
correction always cuts the conversation off. While the learner is in a
roundabout, a junction or the middle of a task, a question waits until it is over.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
import urllib.request
from typing import Callable, Optional

import numpy as np

OLLAMA = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
LLM = os.environ.get("AISTRUCTOR_LLM", "qwen3:4b")
WHISPER = os.environ.get("AISTRUCTOR_STT", "large-v3-turbo")
RATE = 16000


# ---------------------------------------------------------------- ears

class Utterances:
    """Cuts a stream of microphone audio into what the learner said, by loudness.
    Feed it 30 ms frames; it returns a whole utterance when the learner stops talking."""

    def __init__(self, rate: int = RATE, start_ms: int = 150, end_ms: int = 700, max_s: float = 12.0):
        self.rate = rate
        self.frame = int(rate * 0.03)
        self.start_n, self.end_n = start_ms // 30, end_ms // 30
        self.max_n = int(max_s / 0.03)
        self.noise = None
        self._buf: list = []
        self._loud = self._quiet = 0
        self._talking = False

    def feed(self, frame: np.ndarray) -> Optional[np.ndarray]:
        rms = float(np.sqrt(np.mean(np.square(frame.astype(np.float32)))) + 1e-9)
        if self.noise is None:
            self.noise = rms
        if not self._talking:
            self.noise = 0.95 * self.noise + 0.05 * rms  # follow the road and engine noise
        loud = rms > max(self.noise * 3.0, 0.01)
        if not self._talking:
            self._loud = self._loud + 1 if loud else 0
            self._buf = (self._buf + [frame])[-self.start_n - 3:]
            if self._loud >= self.start_n:
                self._talking, self._quiet = True, 0
            return None
        self._buf.append(frame)
        self._quiet = 0 if loud else self._quiet + 1
        if self._quiet >= self.end_n or len(self._buf) >= self.max_n:
            audio = np.concatenate(self._buf)
            self._buf, self._talking, self._loud = [], False, 0
            return audio
        return None

    def reset(self) -> None:
        self._buf, self._talking, self._loud = [], False, 0


class Ears:
    """Listens all the time, hands-free, and calls `on_text` with what the learner said.
    It does not listen while the instructor is speaking, so it never hears itself."""

    def __init__(self, on_text: Callable[[str], None], speaking: Optional[threading.Event] = None,
                 model: str = WHISPER):
        self.on_text = on_text
        self.speaking = speaking
        self.model_name = model
        self._model = None
        self._cut = Utterances()
        self._stop = threading.Event()
        self._quiet_until = 0.0

    def _stt(self):
        if self._model is None:
            from faster_whisper import WhisperModel
            try:
                self._model = WhisperModel(self.model_name, device="cuda", compute_type="float16")
            except Exception:  # no NVIDIA GPU: slower, on the processor
                self._model = WhisperModel(self.model_name, device="cpu", compute_type="int8")
        return self._model

    def transcribe(self, audio: np.ndarray) -> str:
        segments, _ = self._stt().transcribe(audio.astype(np.float32), language="ar", beam_size=1,
                                             vad_filter=True, condition_on_previous_text=False)
        return " ".join(s.text.strip() for s in segments).strip()

    def start(self) -> "Ears":
        threading.Thread(target=self._run, daemon=True).start()
        return self

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        import sounddevice as sd

        self._stt()  # load before listening, so the first question is not slow
        with sd.InputStream(samplerate=RATE, channels=1, dtype="float32", blocksize=self._cut.frame) as mic:
            while not self._stop.is_set():
                frame, _ = mic.read(self._cut.frame)
                if self.speaking is not None and self.speaking.is_set():
                    self._quiet_until = time.time() + 0.4  # and a moment after, for the echo in the car
                if time.time() < self._quiet_until:
                    self._cut.reset()
                    continue
                audio = self._cut.feed(frame[:, 0])
                if audio is None or len(audio) < RATE * 0.4:
                    continue
                try:
                    text = self.transcribe(audio)
                except Exception as e:
                    print(f"could not hear ({type(e).__name__}: {e})", file=sys.stderr)
                    continue
                if len(text) >= 2:
                    self.on_text(text)


# ---------------------------------------------------------------- brain

def system_prompt(name: Optional[str], female: bool) -> str:
    who = f"اسم {'المتدرّبة' if female else 'المتدرّب'} {name}." if name else ""
    you = "مدرّبة" if female else "مدرّب"
    to = "متدرّبة، فخاطبها بصيغة المؤنث (إنتي، حارتج، سوقي)" if female else "متدرّب، فخاطبه بصيغة المذكّر (إنت، حارتك، سوق)"
    return (
        f"إنت {you} سواقة إماراتي في العين، معك {to}. {who} "
        "تحكي باللهجة الإماراتية بس، بجملة أو جملتين قصيرة، لأنه يسوق وما يقدر يسمع كلام طويل. "
        "إنت تعرف قوانين السواقة في الإمارات وفحص الشارع في أبوظبي: نجاح أو رسوب، والأخطاء اللي ترسّب: "
        "المراية والالتفات قبل التحويل، الثبات في الحارة، الدوّارات، مراية الوسط قبل البريك، والتحرّك بأمان. "
        "ترتيب تغيير الحارة: إشارة، مراية، التفات، تحويل. عند الإشارة الصفرا الأحسن التوقّف. "
        "لازم يشوف تواير السيارة اللي قدّامه وشوي من الأرض لما يوقف. "
        "إنت اللي تقرّر الطريق والأوامر، والطالب ينفّذ. لا تعطي أمر سواقة جديد من عندك، "
        "ولا تقول له يسوي شي خطر أو مخالف أبد، ولو طلب. إذا سأل عن غلطة، اشرح ليش غلط وكيف يصلّحها. "
        "إذا شي مب واضح أو ما تعرفه، قول ما تعرف. لا تكتب رموز ولا قوائم ولا إيموجي، كلام ينقال بس."
    )


def context_text(ctx: dict) -> str:
    lines = []
    if ctx.get("stage"):
        lines.append(f"الحصة: {ctx['stage']}")
    if ctx.get("minutes") is not None:
        lines.append(f"صار لنا {ctx['minutes']:.0f} دقيقة")
    if ctx.get("speed_kmh") is not None:
        lines.append(f"السرعة الحين {ctx['speed_kmh']:.0f} كم/س")
    if ctx.get("next"):
        lines.append(f"الأمر الجاي: {ctx['next']}")
    for m in ctx.get("mistakes", [])[-3:]:
        lines.append(f"غلطة قبل شوي: {m}")
    if ctx.get("praise"):
        lines.append(f"سوّى زين: {ctx['praise']}")
    return "وضع الحصة الحين (للمدرّب بس، لا تقراه للطالب):\n" + "\n".join(lines) if lines else ""


def clean(reply: str) -> str:
    """What the model wrote, as something to say: no thinking tags, no symbols, two sentences at most."""
    import re
    reply = re.sub(r"<think>.*?</think>", "", reply, flags=re.S)
    reply = re.sub(r"[*#_`>\-•]+", " ", reply)
    reply = re.sub(r"\s+", " ", reply).strip()
    parts = re.split(r"(?<=[.!؟?])\s+", reply)
    return " ".join(parts[:2]).strip()


class Brain:
    def __init__(self, name: Optional[str] = None, female: bool = False, model: str = LLM, host: str = OLLAMA):
        self.model, self.host = model, host.rstrip("/")
        self.system = system_prompt(name, female)
        self.history: list = []

    def answer(self, heard: str, ctx: dict) -> str:
        messages = [{"role": "system", "content": self.system}]
        c = context_text(ctx)
        if c:
            messages.append({"role": "system", "content": c})
        messages += self.history[-8:] + [{"role": "user", "content": heard}]
        body = json.dumps({"model": self.model, "messages": messages, "stream": False, "think": False,
                           "options": {"temperature": 0.4, "num_predict": 120}}).encode()
        req = urllib.request.Request(f"{self.host}/api/chat", body, {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            reply = clean(json.load(r)["message"]["content"])
        self.history += [{"role": "user", "content": heard}, {"role": "assistant", "content": reply}]
        return reply


# ---------------------------------------------------------------- the conversation

WAIT = ("لحظة، خلّنا نخلص هني وبعدين أرد عليك.", "لحظة، خلّينا نخلص هني وبعدين أرد عليج.")
DIDNT_GET = ("ما سمعتك زين، عيد لو سمحت.", "ما سمعتج زين، عيدي لو سمحتي.")
NO_BRAIN = ("ما أقدر أجاوب الحين، بس ركّز على الطريق.", "ما أقدر أجاوب الحين، بس ركّزي على الطريق.")


class Conversation:
    """Glues ears, brain and voice together, and keeps the conversation out of the way of the driving.

    `update(ctx)` is called every frame with what is happening: when `ctx["busy"]` is set
    (a roundabout or junction close ahead, a task under way, a mistake a moment ago) a
    question waits and the learner is told so; it is answered once the road is calm."""

    def __init__(self, speaker, brain: Optional[Brain] = None, female: bool = False, listen: bool = True):
        self.speaker = speaker
        self.brain = brain or Brain(female=female)
        self.f = 1 if female else 0
        self.pending: Optional[str] = None
        self.ctx: dict = {}
        self.log: list = []  # (t, who, text) for the lesson report
        self._lock = threading.Lock()
        self._thinking = False
        self.ears = Ears(self.heard, speaker.speaking) if listen else None

    def start(self) -> "Conversation":
        if self.ears:
            self.ears.start()
        return self

    def stop(self) -> None:
        if self.ears:
            self.ears.stop()

    def heard(self, text: str) -> None:
        with self._lock:
            self.log.append((self.ctx.get("t", 0.0), "learner", text))
            if self.ctx.get("busy"):
                if self.pending is None:
                    self.speaker.say(WAIT[self.f])
                self.pending = text
                return
        self._reply(text)

    def update(self, ctx: dict) -> None:
        with self._lock:
            self.ctx = ctx
            if self.pending and not ctx.get("busy") and not self._thinking:
                text, self.pending = self.pending, None
            else:
                return
        self._reply(text)

    def _reply(self, text: str) -> None:
        self._thinking = True

        def run():
            try:
                reply = self.brain.answer(text, dict(self.ctx))
            except Exception as e:
                print(f"the instructor could not think ({type(e).__name__}: {e})", file=sys.stderr)
                reply = NO_BRAIN[self.f]
            finally:
                self._thinking = False
            if not reply:
                reply = DIDNT_GET[self.f]
            if self.ctx.get("busy"):  # the road got busy while thinking: wait for calm, keep it short
                reply = reply.split("،")[0]
            self.log.append((self.ctx.get("t", 0.0), "instructor", reply))
            self.speaker.say(reply)
        threading.Thread(target=run, daemon=True).start()
