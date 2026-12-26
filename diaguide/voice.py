"""Module 5: local voice. STT = faster-whisper, TTS = Piper. Audio never leaves the machine (RG 22)."""
import io
import math
import re
from threading import Lock
import wave
from functools import lru_cache

from . import config, emergency

_stt_lock = Lock()
_tts_lock = Lock()
_VOCAB = {
    "fr": "glycémie, hémoglobine glyquée, diabète, hypoglycémie, hyperglycémie, metformine, insuline, milligrammes par décilitre, grammes par litre, millimoles par litre, glucides, HbA1c",
    "en": "glucose, diabetes, insulin, metformin, blood sugar, milligrams per deciliter, millimoles per liter, A1C, HbA1c, carbohydrates",
}


class AudioTooLong(ValueError):
    pass


@lru_cache(maxsize=1)
def _whisper():
    from faster_whisper import WhisperModel
    return WhisperModel(config.STT_MODEL, device="cpu", compute_type="int8")


def _decode(data):
    """Bound decoded samples too, including browser WebM without duration metadata."""
    import av
    import numpy as np
    rate = 16000
    pcm = bytearray()
    with av.open(io.BytesIO(data)) as container:
        if not container.streams.audio:
            raise ValueError("Audio stream missing")
        if container.duration and container.duration / av.time_base > config.MAX_AUDIO_SECONDS:
            raise AudioTooLong("Recording too long")
        resampler = av.AudioResampler(format="s16", layout="mono", rate=rate)
        def append(frame):
            for chunk in resampler.resample(frame):
                if len(pcm) + 2*chunk.samples > 2*rate*config.MAX_AUDIO_SECONDS:
                    raise AudioTooLong("Recording too long")
                pcm.extend(chunk.to_ndarray().tobytes())
        for frame in container.decode(audio=0):
            frame.pts = None
            append(frame)
        if pcm:
            append(None)
    if not pcm:
        raise ValueError("Audio stream empty")
    return np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0


def _read(samples, **options):
    segments, info = _whisper().transcribe(samples, beam_size=5, vad_filter=True, **options)
    rows = list(segments)
    text = " ".join(s.text.strip() for s in rows).strip()
    score = sum(s.avg_logprob for s in rows)/len(rows) if rows else -10
    uncertain = not text or not math.isfinite(score) or any(
        s.avg_logprob < config.STT_MIN_CONFIDENCE or s.no_speech_prob > .75 for s in rows)
    return dict(text=text, lang=info.language, low_confidence=uncertain,
                confidence=round(math.exp(min(0,score)),3) if math.isfinite(score) else 0)


def transcribe(audio_bytes: bytes, suffix: str = ".wav", language="auto") -> dict:
    """Keep the independent raw pass for safety. Never auto-send a dictation."""
    samples = _decode(audio_bytes)
    duration = round(len(samples)/16000, 2)
    with _stt_lock:
        raw = _read(samples)
        lang = language if language in _VOCAB else raw["lang"]
        guided = None
        if raw["text"] and lang in _VOCAB:
            try:
                guided = _read(samples, language=lang, hotwords=_VOCAB[lang],
                               temperature=0.0, condition_on_previous_text=False)
            except (ValueError, RuntimeError):
                # A failed optional pass must not hide an alert in the original.
                raw["low_confidence"] = True
    primary = guided if guided and not guided["low_confidence"] else raw
    other = raw if primary is guided else guided
    alternate = other["text"] if other and other["text"] != primary["text"] else ""
    return dict(primary, duration=duration, alternate=alternate,
                lang=lang if lang in _VOCAB else "fr",
                low_confidence=raw["low_confidence"] or primary["low_confidence"]
                or raw["lang"] not in _VOCAB or len(primary["text"])>1000)


def screen(result, graph_check):
    """Emergency status is the union of the two readings, including weak ones."""
    from .conversation import medicines
    readings = [result["text"]]
    if result.get("alternate"):
        readings.append(result["alternate"])
    alert = uncertain = False
    for text in readings:
        hit, review = emergency.voice_screen(text)
        uncertain |= review
        alert |= hit
        if text and not alert:
            try:
                alert |= bool(graph_check(text))
            except Exception:
                uncertain = True
    result["emergency"] = alert
    result["text"] = re.sub(r"\b[Mm]aglycémie\b", "Ma glycémie",result["text"])
    if len(readings)>1 and len({emergency.normalize(t).strip(" .!?").replace("’","'") for t in readings})==1:
        result["alternate"]=""
    result["uncertain_reading"] = uncertain
    result["alert"] = emergency.alert(result["text"], result["lang"]) if alert else None
    result["needs_review"] = uncertain or bool(result["low_confidence"]) or bool(result.get("alternate")) or any(
        medicines(text) or re.search(r"\b(?:dose\w*|unite\w*|units?|mg|mmol|insulin\w*|metformin\w*|medicament\w*)\b",
                  emergency.normalize(text)) for text in readings)
    return result


@lru_cache(maxsize=2)
def _voice(lang: str):
    from piper_tts import PiperVoice
    return PiperVoice.load(str(config.PIPER_VOICES_DIR / f"{config.PIPER_VOICE[lang]}.onnx"))


_UNITS = (
    (r"mg\s*/\s*d[lL]", "milligrammes par décilitre", "milligrams per deciliter"),
    (r"mmol\s*/\s*l", "millimoles par litre", "millimoles per liter"),
    (r"g\s*/\s*l", "grammes par litre", "grams per liter"),
    (r"mg", "milligrammes", "milligrams"),
    (r"µg|μg|mcg", "microgrammes", "micrograms"),
    (r"ui|iu", "unités internationales", "international units"),
    (r"mmhg", "millimètres de mercure", "millimeters of mercury"),
)
_TERMS = (
    (r"hba1c", "hémoglobine glyquée", "hemoglobin A one C"),
    (r"a1c", "A un C", "A one C"),
    (r"dt1", "diabète de type un", "type one diabetes"),
    (r"dt2", "diabète de type deux", "type two diabetes"),
    (r"oms", "Organisation mondiale de la santé", "World Health Organization"),
)


def speakable(text: str, lang: str = "fr") -> str:
    """RG 23: TTS does not read sources, citations or markdown."""
    fr = lang != "en"
    text = re.sub(r"\[(\d+(?:,\s*\d+)*)\]", "", text)
    text = re.sub(r"\[([^\]]+)\]\(https?://[^)]+\)", r"\1", text)
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"(?m)^\s*(?:>\s+(?=[^\d\s])|[-•]\s+)", "", text)
    text = re.sub(r"[*_#\x60]", "", text)
    for symbol, french, english in (("<=","inférieur ou égal à","less than or equal to"),
            (">=","supérieur ou égal à","greater than or equal to"),
            ("≤","inférieur ou égal à","less than or equal to"),("≥","supérieur ou égal à","greater than or equal to"),
            ("<","inférieur à","less than"),(">","supérieur à","greater than"),("%","pour cent","percent")):
        text=text.replace(symbol," "+(french if fr else english)+" ")
    for pattern,french,english in _UNITS:
        text=re.sub(r"(?<=\d)\s*(?:"+pattern+r")\b"," "+(french if fr else english),text,flags=re.I)
    for pattern,french,english in _TERMS:
        text=re.sub(r"\b(?:"+pattern+r")\b",french if fr else english,text,flags=re.I)
    digits=("zéro un deux trois quatre cinq six sept huit neuf" if fr else
            "zero one two three four five six seven eight nine").split()
    def decimal(m):
        integer=m[1] if int(m[1])>9 else digits[int(m[1])]
        return integer+(" virgule " if fr else " point ")+" ".join(digits[int(n)] for n in m[2])
    text=re.sub(r"(?<=\d)\s*[–-]\s*(?=\d)", " à " if fr else " to ",text)
    text=re.sub(r"\b(\d{1,4})[.,](\d+)\b",decimal,text)
    text=re.sub(r"\s+([.,;!?])",r"\1",text)
    text=re.sub(r"(?<=[^\s.!?:;])\s*\n+",". ",text)
    return " ".join(text.split())


def synthesize(text: str, lang: str, rate: float = 1.0) -> bytes:
    """Returns WAV bytes."""
    from piper_tts.config import SynthesisConfig
    lang=lang if lang in config.PIPER_VOICE else "fr"
    options=SynthesisConfig(length_scale=1.06/rate, noise_scale=.5, noise_w_scale=.6,
                            sentence_silence=.22/rate, volume=.92)
    buf = io.BytesIO()
    with _tts_lock, wave.open(buf, "wb") as wf:
        _voice(lang).synthesize_wav(speakable(text,lang),wf,syn_config=options)
    return buf.getvalue()
