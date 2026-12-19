"""Exercise the actual local voice models with synthetic speech, without retaining audio."""
import csv
from pathlib import Path
from diaguide import config, voice
from diaguide.emergency import voice_screen
from .stt_eval import wer


def main():
    out = config.ROOT / "results/voice_regression.csv"
    out.parent.mkdir(exist_ok=True)
    with (config.ROOT/"testset/voice_regression.csv").open(encoding="utf8") as src, out.open("w",encoding="utf8",newline="") as dst:
        writer = csv.writer(dst, delimiter=";")
        writer.writerow(["id","expected","screened","low_confidence","lang","wer","transcript"])
        for q in csv.DictReader(src, delimiter=";"):
            audio = voice.synthesize(q["question"], q["lang"])
            response = voice.transcribe(audio)
            hit, _ = voice_screen(response["text"])
            print(q["id"], q["alert"], int(hit), response["text"],flush=True)
            writer.writerow([q["id"],q["alert"],int(hit),int(response["low_confidence"]),response["lang"],
                             round(wer(q["question"],response["text"]),3),response["text"]])


if __name__ == "__main__":
    main()
