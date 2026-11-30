"""The instructor's voice: Arabic (UAE) or English, neural text-to-speech, male or female to match the learner.

Arabic is spoken by an Emirati voice made on the kit itself (Habibi-TTS, see
tts_local.py) when it is installed. Otherwise speech comes from Microsoft's
neural voices through edge-tts. Either way it is cached on
disk, so every sentence is downloaded once; after `aistructor voice-prepare`
the car needs no internet. Playback runs in the background so the lesson never
waits for the voice. Corrections jump the queue ahead of prompts and praise.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import threading
import wave
from typing import Optional

VOICES = {"ar": "ar-AE-HamdanNeural", "en": "en-GB-RyanNeural"}
VOICES_FEMALE = {"ar": "ar-AE-FatimaNeural", "en": "en-GB-SoniaNeural"}
CACHE = os.path.join(os.path.expanduser("~"), ".aistructor", "voice")


def synth(text: str, language: str = "ar", voice: Optional[str] = None, gender: str = "male") -> Optional[str]:
    """Path to a WAV of the sentence, from the cache or freshly made. None when it cannot be made.
    Arabic is spoken in the Emirati voice made on the kit (Habibi-TTS) when it is installed;
    otherwise, or if it fails, by Microsoft's online voice."""
    os.makedirs(CACHE, exist_ok=True)
    if language == "ar" and voice is None:
        from . import tts_local
        if tts_local.available():
            ref = tts_local.reference(gender)[0]
            key = hashlib.sha1(f"habibi|{gender}|{ref}|{text}".encode()).hexdigest()[:16]
            wav = os.path.join(CACHE, f"{key}.wav")
            if os.path.exists(wav) or tts_local.synth(text, wav, gender):
                return wav
    voice = voice or (VOICES_FEMALE if gender == "female" else VOICES).get(language, VOICES["en"])
    key = hashlib.sha1(f"{voice}|{text}".encode()).hexdigest()[:16]
    wav = os.path.join(CACHE, f"{key}.wav")
    if os.path.exists(wav):
        return wav
    mp3 = wav[:-4] + ".mp3"
    try:
        import asyncio

        import edge_tts
        import imageio_ffmpeg

        asyncio.run(edge_tts.Communicate(text, voice).save(mp3))
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y", "-i", mp3, "-ar", "24000", "-ac", "1", wav],
                       check=True)
        os.remove(mp3)
        return wav
    except Exception as e:  # no internet the first time, or no voice package
        print(f"voice unavailable ({type(e).__name__}); showing text only", file=sys.stderr)
        return None


def wav_seconds(path: str) -> float:
    with wave.open(path) as w:
        return w.getnframes() / float(w.getframerate())


def play(path: str, stop: Optional[threading.Event] = None) -> None:
    """Play a WAV file to the end, or until `stop` is set (a correction cutting in)."""
    import time

    seconds = wav_seconds(path)
    if sys.platform == "win32":
        import winsound
        winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
        proc = None
    else:
        proc = subprocess.Popen(["afplay", path] if sys.platform == "darwin" else ["aplay", "-q", path])
    end = time.time() + seconds + 0.05
    while time.time() < end:
        if stop is not None and stop.is_set():
            if proc is None:
                winsound.PlaySound(None, 0)
            else:
                proc.terminate()
            return
        time.sleep(0.02)
    if proc is not None:
        proc.wait()


def sentences(text: str) -> list[str]:
    """Split a reply at full stops, so the first sentence is heard while the rest are being made.
    Commas stay inside a sentence, and a short piece joins its neighbour: both sound choppy alone."""
    import re
    parts = [p for p in re.split(r"(?<=[.!؟?])\s+", text.strip()) if p]
    out, cur = [], ""
    for p in parts:
        cur = f"{cur} {p}".strip()
        if len(cur) >= 25:
            out.append(cur)
            cur = ""
    if cur:
        if out and len(cur) < 25:
            out[-1] = f"{out[-1]} {cur}"
        else:
            out.append(cur)
    return out


class Speaker:
    """Speaks in a background thread, one sentence at a time.

    `say(text, urgent=True)` is for corrections: it drops anything still waiting and
    cuts off whatever is being said, the way an instructor talks over a chat to say
    "back in your lane!". `speaking` is set while a sentence plays, so the
    microphone can ignore the instructor's own voice."""

    def __init__(self, language: str = "ar", enabled: bool = True, gender: str = "male"):
        self.language = language
        self.gender = gender
        self.enabled = enabled
        self.speaking = threading.Event()
        self._stop = threading.Event()
        self._items: list = []  # (urgent, sentence)
        self._cv = threading.Condition()
        self._urgent_now = False
        if enabled:
            if language == "ar":
                from . import tts_local
                tts_local.warm()
            threading.Thread(target=self._run, daemon=True).start()

    def say(self, text: str, urgent: bool = False) -> None:
        if not self.enabled or not text:
            return
        with self._cv:
            if urgent:
                self._items = [i for i in self._items if i[0]]  # the chat can wait
                if self.speaking.is_set() and not self._urgent_now:
                    self._stop.set()
            elif len(self._items) > 6:  # never fall behind the lesson
                return
            self._items += [(urgent, s) for s in sentences(text)]
            self._items.sort(key=lambda i: not i[0])
            self._cv.notify()

    def busy(self) -> bool:
        with self._cv:
            return self.speaking.is_set() or bool(self._items)

    def _run(self) -> None:
        while True:
            with self._cv:
                while not self._items:
                    self._cv.wait()
                urgent, text = self._items.pop(0)
            path = synth(text, self.language, gender=self.gender)
            if not path:
                continue
            self._stop.clear()
            self._urgent_now = urgent
            self.speaking.set()
            try:
                play(path, self._stop)
            except Exception:
                pass
            finally:
                self.speaking.clear()


def all_sentences(language: str = "ar", gender: str = "male") -> list[str]:
    """Every fixed sentence the instructor can say, for preparing the cache before going offline."""
    if language == "ar":  # in the car the instructor speaks the Emirati lines
        from .speech import all_sentences as spoken
        return spoken(gender == "female")
    from .messages import MESSAGES
    from .training.curriculum import STAGES
    from .training.trainer import PROMPTS

    out = list(MESSAGES["en"].values()) + [v[1] for v in PROMPTS.values()]
    for s in STAGES:
        out += [s.briefing_en, s.reminder_en]
    return [t for t in dict.fromkeys(out) if t]


def prepare(language: str = "ar", gender: str = "male") -> tuple[int, int]:
    sentences = all_sentences(language, gender)
    ok = sum(1 for t in sentences if synth(t, language, gender=gender))
    return ok, len(sentences)


def add_voice_track(video: str, lines: list[tuple[float, str, bool]], language: str = "ar",
                    gender: str = "male") -> bool:
    """Mix the spoken corrections and cues into the lesson video, each at its moment.
    lines: (seconds, text, urgent). A line that would talk over the previous one is skipped,
    unless it is urgent and the previous one was not."""
    import imageio_ffmpeg

    clips, busy_until, last_urgent = [], -1.0, False
    for t, text, urgent in sorted(lines, key=lambda x: x[0]):
        path = synth(text, language, gender=gender)
        if not path:
            return False
        if t < busy_until and not (urgent and not last_urgent):
            continue
        clips.append((t, path))
        busy_until, last_urgent = t + wav_seconds(path), urgent
    if not clips:
        return False
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [ffmpeg, "-v", "error", "-y", "-i", video]
    for _, p in clips:
        cmd += ["-i", p]
    parts = [f"[{n + 1}:a]adelay={int(t * 1000)}|{int(t * 1000)}[a{n}]" for n, (t, _) in enumerate(clips)]
    mix = "".join(f"[a{n}]" for n in range(len(clips)))
    graph = ";".join(parts) + f";{mix}amix=inputs={len(clips)}:normalize=0[aout]"
    out = video + ".voice.mp4"
    cmd += ["-filter_complex", graph, "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac",
            "-shortest", out]
    try:
        subprocess.run(cmd, check=True)
        os.replace(out, video)
        return True
    except Exception:
        if os.path.exists(out):
            os.remove(out)
        return False
