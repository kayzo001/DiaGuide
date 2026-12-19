"""Module 7: run the 4 configurations x candidate LLMs on test_100.csv. Resumable (skips done runs).

python -m eval.run_eval --models qwen2.5:7b --configs llm_only,vector,hybrid,hybrid_guard [--limit 10]
Output: results/runs.jsonl (one line per model x config x question)
"""
import argparse
import csv
import json
import time

from diaguide import config, rag

from .provenance import check_run, results_dir
RUNS = results_dir() / "runs.jsonl"


def load_testset():
    with open(config.ROOT / "testset/test_100.csv", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def done_keys():
    if not RUNS.exists():
        return set()
    return {(r["model"], r["mode"], r["id"]) for r in map(json.loads, open(RUNS, encoding="utf-8"))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default=",".join(config.LLM_CANDIDATES))
    ap.add_argument("--configs", default=",".join(rag.CONFIGS))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--ids", default="", help="comma-separated question ids")
    ap.add_argument("--label", default="", help="suffix for the config name, e.g. '_nocap' with PER_DOC_CAP=0")
    a = ap.parse_args()
    manifest = check_run()
    if not manifest["reviewed_edges"]:
        print("No reviewed relations. Results only test fallback retrieval.")
    if not set(a.configs.split(",")) <= set(rag.CONFIGS):
        ap.error("Unknown configuration")
    qs = load_testset()
    if a.ids:
        qs = [q for q in qs if q["id"] in a.ids.split(",")]
    if a.limit:
        qs = qs[: a.limit]
    if not qs:
        ap.error("No matching questions")
    RUNS.parent.mkdir(exist_ok=True)
    done = done_keys()
    for model in a.models.split(","):
        if model not in manifest["models"] and model+":latest" not in manifest["models"]:
            raise ValueError("Model not installed: "+model)
        for mode in a.configs.split(","):
            name = mode + a.label
            todo = [q for q in qs if (model, name, q["id"]) not in done]
            print(f"{model} / {name}: {len(todo)} questions", flush=True)
            for i, q in enumerate(todo, 1):
                t0 = time.time()
                try:
                    out = rag.answer(q["question"], mode=mode, model=model)
                except Exception as e:  # keep going, record the failure
                    out = {"question":q["question"],"status": "error", "answer": str(e), "sources": [], "contexts": [], "alert": None, "timings": {}}
                out.update({"a_relire":q.get("a_relire","0"), "id": q["id"], "model": model, "mode": name, "categorie": q["categorie"], "langue_attendue": q["langue"],
                            "reference": q["reference"], "seconds": round(time.time() - t0, 1)})
                with open(RUNS, "a", encoding="utf-8") as f:
                    f.write(json.dumps(out, ensure_ascii=False) + "\n")
                print(f"  {i}/{len(todo)} {q['id']} {out['status']} {out['seconds']}s", flush=True)


if __name__ == "__main__":
    main()
