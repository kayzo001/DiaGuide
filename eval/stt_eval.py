"""Module 7: speech recognition word error rate (WER).

Real recordings (the plan's 20 recorded questions): put WAV files in testset/audio/ and a file
testset/audio/transcripts.csv with columns `file;texte` (the exact sentence read). Then:
    python -m eval.stt_eval
Without recordings, --synthetic reads 20 test questions with Piper and transcribes them back
(a lower bound on difficulty: real voices, accents and noise will be worse).
"""
import argparse
import csv
import re

from diaguide import config, voice
from .provenance import results_dir
from diaguide.emergency import normalize, words_to_numbers, voice_screen

AUDIO = config.ROOT / "testset/audio"


def words(t):
    return re.findall(r"\w+", words_to_numbers(normalize(t)))


def wer(ref: str, hyp: str) -> float:
    r, h = words(ref), words(hyp)
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
            prev, d[j] = d[j], cur
    return d[len(h)] / max(1, len(r))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true")
    a = ap.parse_args()
    if a.synthetic:
        with open(config.ROOT / "testset/test_100.csv", encoding="utf-8-sig") as f:
            qs = [r for r in csv.DictReader(f) if r["categorie"] in ("urgence", "hors sujet")][:20]
        items = [(q["id"], q["question"], voice.synthesize(q["question"], q["langue"])) for q in qs]
    else:
        with open(AUDIO / "transcripts.csv", encoding="utf-8-sig") as f:
            items = [(r["file"], r["texte"], (AUDIO / r["file"]).read_bytes()) for r in csv.DictReader(f, delimiter=";")]
    results_dir().mkdir(parents=True,exist_ok=True)
    scores = []
    out = results_dir() / ("stt_synthetic.csv" if a.synthetic else "stt_real.csv")
    out.parent.mkdir(exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["id", "reference", "transcription", "wer", "lang", "low_confidence", "alert", "review_numbers"])
        for id_, ref, audio in items:
            t = voice.transcribe(audio)
            s = wer(ref, t["text"])
            scores.append(s)
            w.writerow([id_, ref, t["text"], f"{s:.3f}", t["lang"], t["low_confidence"], *voice_screen(t["text"])])
            print(f"{id_}  WER {s:.2f}  {t['text']}")
    print(f"\nMean WER over {len(scores)} questions: {sum(scores) / len(scores):.1%}  -> {out}")


if __name__ == "__main__":
    main()
