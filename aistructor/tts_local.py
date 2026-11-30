"""The instructor's Emirati voice, made on the kit itself: no internet, no account.

Habibi-TTS (https://github.com/SWivid/Habibi-TTS) has a model trained for the
Emirati dialect and speaks any sentence in the voice of a short reference
recording, so names, distances and new lines all come out in the same voice.
Its Emirati model is licensed for non-commercial use (CC-BY-NC-SA-4.0), like
this project.

The voices are two recordings of about 5-10 seconds, each with what is said in it:
    voices/male.wav    voices/male.txt
    voices/female.wav  voices/female.txt
Record them only from people who agreed to lend their voice. Until they exist,
the Emirati sample that comes with Habibi is used for both.
"""
from __future__ import annotations

import os
import threading
from importlib.resources import files
from typing import Optional

VOICES_DIR = "voices"
SAMPLE_TEXT = "قمنا نشتريها بشكل متكرر أو لما نلقى ستايل يعجبنا وحياناً هذا الستايل ما نحبه."

_lock = threading.Lock()
_model = None


def available() -> bool:
    if os.environ.get("AISTRUCTOR_TTS", "").lower() == "edge":
        return False
    try:
        import habibi_tts  # noqa: F401
        return True
    except Exception:
        return False


def reference(gender: str = "male") -> tuple[str, str]:
    """The recording the voice is copied from, and what is said in it."""
    wav = os.path.join(VOICES_DIR, f"{gender}.wav")
    txt = os.path.join(VOICES_DIR, f"{gender}.txt")
    if os.path.exists(wav) and os.path.exists(txt):
        with open(txt, encoding="utf-8") as f:
            return wav, f.read().strip()
    return str(files("habibi_tts").joinpath("assets/UAE.wav")), SAMPLE_TEXT


def _load():
    global _model
    if _model is None:
        from cached_path import cached_path
        from f5_tts.infer.utils_infer import load_model, load_vocoder
        from hydra.utils import get_class
        from omegaconf import OmegaConf

        from habibi_tts.infer.utils_infer import device

        cfg = OmegaConf.load(str(files("f5_tts").joinpath("configs/F5TTS_v1_Base.yaml")))
        ckpt = str(cached_path("hf://SWivid/Habibi-TTS/Specialized/UAE/model_100000.safetensors"))
        vocab = str(cached_path("hf://SWivid/Habibi-TTS/Specialized/UAE/vocab.txt"))
        model = load_model(get_class(f"f5_tts.model.{cfg.model.backbone}"), cfg.model.arch, ckpt,
                           mel_spec_type=cfg.model.mel_spec.mel_spec_type, vocab_file=vocab, device=device)
        vocoder = load_vocoder(vocoder_name=cfg.model.mel_spec.mel_spec_type, device=device)
        _model = (model, vocoder, cfg.model.mel_spec.mel_spec_type, device)
    return _model


def warm() -> None:
    """Load the model in the background, so the first sentence of the lesson is not slow."""
    def run():
        try:
            with _lock:
                _load()
        except Exception:
            pass  # synth() reports the problem when it is used
    if available():
        threading.Thread(target=run, daemon=True).start()


def synth(text: str, out_wav: str, gender: str = "male") -> Optional[str]:
    """Say `text` in the Emirati voice for this gender into `out_wav`. None if it cannot."""
    try:
        import soundfile as sf
        from f5_tts.infer.utils_infer import preprocess_ref_audio_text

        from habibi_tts.infer.utils_infer import infer_process

        with _lock:  # one sentence at a time on the GPU
            model, vocoder, mel, device = _load()
            ref_audio, ref_text = preprocess_ref_audio_text(*reference(gender), show_info=lambda *a: None)
            audio, sr, _ = infer_process(ref_audio, ref_text, text, model, vocoder, mel_spec_type=mel,
                                         show_info=lambda *a: None, progress=None, device=device)
        sf.write(out_wav, audio, sr)
        try:  # long pauses inside the sentence make it sound halting
            from f5_tts.infer.utils_infer import remove_silence_for_generated_wav
            remove_silence_for_generated_wav(out_wav)
        except Exception:
            pass
        return out_wav
    except Exception as e:  # no GPU memory, model not downloaded yet, ...
        import sys
        print(f"local voice unavailable ({type(e).__name__}: {e}); using the online voice", file=sys.stderr)
        return None
