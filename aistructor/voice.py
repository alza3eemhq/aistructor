"""The instructor's voice: Arabic (UAE) or English, neural text-to-speech.

Speech comes from Microsoft's neural voices through edge-tts and is cached on
disk, so every sentence is downloaded once; after `aistructor voice-prepare`
the car needs no internet. Playback runs in the background so the lesson never
waits for the voice. Corrections jump the queue ahead of prompts and praise.
"""
from __future__ import annotations

import hashlib
import os
import queue
import subprocess
import sys
import threading
import wave
from typing import Optional

VOICES = {"ar": "ar-AE-HamdanNeural", "en": "en-GB-RyanNeural"}
CACHE = os.path.join(os.path.expanduser("~"), ".aistructor", "voice")


def synth(text: str, language: str = "ar", voice: Optional[str] = None) -> Optional[str]:
    """Path to a WAV of the sentence, from the cache or freshly made. None when it cannot be made."""
    voice = voice or VOICES.get(language, VOICES["en"])
    os.makedirs(CACHE, exist_ok=True)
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


def play(path: str) -> None:
    """Blocking playback of a WAV file."""
    if sys.platform == "win32":
        import winsound
        winsound.PlaySound(path, winsound.SND_FILENAME)
    elif sys.platform == "darwin":
        subprocess.run(["afplay", path], check=False)
    else:
        subprocess.run(["aplay", "-q", path], check=False)


class Speaker:
    """Speaks in a background thread. `say(text, urgent=True)` for corrections."""

    def __init__(self, language: str = "ar", enabled: bool = True):
        self.language = language
        self.enabled = enabled
        self._q: "queue.PriorityQueue" = queue.PriorityQueue(maxsize=3)
        self._n = 0
        if enabled:
            threading.Thread(target=self._run, daemon=True).start()

    def say(self, text: str, urgent: bool = False) -> None:
        if not self.enabled or not text:
            return
        self._n += 1
        try:
            self._q.put_nowait((0 if urgent else 1, self._n, text))
        except queue.Full:  # never fall behind the lesson: drop what is stale
            if urgent:
                try:
                    self._q.get_nowait()
                    self._q.put_nowait((0, self._n, text))
                except (queue.Empty, queue.Full):
                    pass

    def _run(self) -> None:
        while True:
            _, _, text = self._q.get()
            path = synth(text, self.language)
            if path:
                try:
                    play(path)
                except Exception:
                    pass


def all_sentences(language: str = "ar") -> list[str]:
    """Every fixed sentence the instructor can say, for preparing the cache before going offline."""
    from .messages import MESSAGES
    from .training.curriculum import STAGES
    from .training.trainer import PROMPTS

    i = 0 if language == "ar" else 1
    out = list(MESSAGES.get(language, MESSAGES["en"]).values())
    out += [v[i] for v in PROMPTS.values()]
    for s in STAGES:
        out += [s.briefing_ar if i == 0 else s.briefing_en, s.reminder_ar if i == 0 else s.reminder_en]
    if language == "ar":  # what is actually spoken in the car, in the Emirati dialect
        from .speech import all_sentences as spoken
        out += spoken()
    return [t for t in dict.fromkeys(out) if t]


def prepare(language: str = "ar") -> tuple[int, int]:
    sentences = all_sentences(language)
    ok = sum(1 for t in sentences if synth(t, language))
    return ok, len(sentences)


def add_voice_track(video: str, lines: list[tuple[float, str, bool]], language: str = "ar") -> bool:
    """Mix the spoken corrections and cues into the lesson video, each at its moment.
    lines: (seconds, text, urgent). A line that would talk over the previous one is skipped,
    unless it is urgent and the previous one was not."""
    import imageio_ffmpeg

    clips, busy_until, last_urgent = [], -1.0, False
    for t, text, urgent in sorted(lines, key=lambda x: x[0]):
        path = synth(text, language)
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
