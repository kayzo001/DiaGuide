"""Module 5: local voice. STT = faster-whisper, TTS = Piper. Audio never leaves the machine (RG 22)."""
import io
import math
import os
import re
import tempfile
import wave
from functools import lru_cache

from . import config


class AudioTooLong(ValueError):
    pass


@lru_cache(maxsize=1)
def _whisper():
    from faster_whisper import WhisperModel
    return WhisperModel(config.STT_MODEL, device="cpu", compute_type="int8")


def transcribe(audio_bytes: bytes, suffix: str = ".wav") -> dict:
    """Returns {text, lang, confidence, low_confidence, duration}. The temp file is deleted right away (RG 22)."""
    fd, path = tempfile.mkstemp(suffix=suffix)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(audio_bytes)
        import av
        with av.open(path) as container:
            if not container.streams.audio:
                raise ValueError("Audio stream missing")
            if container.duration and container.duration / av.time_base > config.MAX_AUDIO_SECONDS:
                raise AudioTooLong("Recording too long")
        segments, info = _whisper().transcribe(path, beam_size=5, vad_filter=True)
        if info.duration > config.MAX_AUDIO_SECONDS:  # RG 20
            raise AudioTooLong(f"{info.duration:.0f}s > {config.MAX_AUDIO_SECONDS}s")
        segs = list(segments)
    finally:
        os.remove(path)
    text = " ".join(s.text.strip() for s in segs).strip()
    logprob = sum(s.avg_logprob for s in segs) / len(segs) if segs else -10.0
    lang = info.language if info.language in ("fr", "en") else "fr"
    return {
        "text": text,
        "lang": lang,
        "confidence": round(math.exp(logprob), 3),
        "low_confidence": not text or logprob < config.STT_MIN_CONFIDENCE,  # RG 24: ask to repeat or type
        "duration": round(info.duration, 1),
    }


@lru_cache(maxsize=2)
def _voice(lang: str):
    from piper_tts import PiperVoice
    return PiperVoice.load(str(config.PIPER_VOICES_DIR / f"{config.PIPER_VOICE[lang]}.onnx"))


def speakable(text: str) -> str:
    """RG 23: TTS does not read sources, citations or markdown."""
    text = re.sub(r"\[\d+(?:,\s*\d+)*\]", "", text)
    text = re.sub(r"https?://\S+", "", text)
    return re.sub(r"[*_#>`]", "", text).strip()


def synthesize(text: str, lang: str) -> bytes:
    """Returns WAV bytes."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        _voice(lang if lang in config.PIPER_VOICE else "fr").synthesize_wav(speakable(text), wf)
    return buf.getvalue()
