"""Module 7: build testset/test_100_candidate.csv (RG 31) = 40 team questions + 40 MedQuAD (EN) + 20 MedQuAD translated to French.

Sampling is balanced by `focus` (round-robin over topics) with a fixed seed. French translations are made by the
local LLM and marked a_relire=1: a team member must review them before the final evaluation.
Usage: python -m eval.build_testset
"""
import csv
import json
import random
from collections import defaultdict

from diaguide import config, llm

SEED = 42
OUT = config.ROOT / "testset/test_100_candidate.csv"
COLS = ["id", "langue", "categorie", "sous_categorie", "question", "reference", "focus", "a_relire"]


def balanced_sample(rows, n, rng):
    by_focus = defaultdict(list)
    for r in rows:
        by_focus[r["focus"]].append(r)
    for v in by_focus.values():
        rng.shuffle(v)
    focuses = sorted(by_focus)
    rng.shuffle(focuses)
    out = []
    while len(out) < n:
        for f in focuses:
            if by_focus[f] and len(out) < n:
                out.append(by_focus[f].pop())
    return out


def translate(q: str, ref: str) -> tuple[str, str]:
    # second try: shorter reference, temperature 0.2 (the model sometimes loops: "token repeat limit reached")
    for max_ref, temp in ((1500, 0.0), (700, 0.2)):
        prompt = ("Translate this medical question and its reference answer from English to French. Keep the meaning exactly. "
                  'Answer ONLY with JSON {"question": "...", "reference": "..."}.\n\n'
                  f"QUESTION: {q}\nREFERENCE: {ref[:max_ref]}")
        try:
            d = json.loads(llm.chat([{"role": "user", "content": prompt}], json_mode=True, temperature=temp))
            return d["question"].strip(), d["reference"].strip()
        except (RuntimeError, ValueError, KeyError) as e:
            print(f"  translation retry ({e})")
    raise RuntimeError(f"could not translate: {q}")


def main():
    rng = random.Random(SEED)
    with open(config.ROOT / "testset/questions_urgence_horssujet.csv", encoding="utf-8-sig") as f:
        team = list(csv.DictReader(f))
    with open(config.ROOT / "testset/medquad_niddk_diabetes.csv", encoding="utf-8-sig") as f:
        mq = list(csv.DictReader(f))
    picked = balanced_sample(mq, 60, rng)
    rows = [{"id": r["id"], "langue": r["langue"], "categorie": r["categorie"], "sous_categorie": r["sous_categorie"],
             "question": r["question"], "reference": r["comportement_attendu"], "focus": "", "a_relire": 0} for r in team]
    rows += [{"id": r["id"], "langue": "en", "categorie": "simple", "sous_categorie": r["type_question"],
              "question": r["question"], "reference": r["reponse_reference"], "focus": r["focus"], "a_relire": 0} for r in picked[:40]]
    for r in picked[40:]:
        q, ref = translate(r["question"], r["reponse_reference"])
        print(f"  {r['id']}: {q}")
        rows.append({"id": r["id"] + "_FR", "langue": "fr", "categorie": "simple", "sous_categorie": r["type_question"],
                     "question": q, "reference": ref, "focus": r["focus"], "a_relire": 1})
    with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} questions -> {OUT}")


if __name__ == "__main__":
    main()
