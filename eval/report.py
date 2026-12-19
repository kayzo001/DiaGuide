"""Module 7: metrics + comparison report from results/runs.jsonl.

python -m eval.report [--ragas N]    (N = number of MedQuAD answers per model/config scored by RAGAS; slow on CPU)
Output: results/summary.csv, results/report.md, results/confusion_<model>.csv
Metrics:
  emergency recall / precision (confusion matrix; RG 33 needs recall = 100%) - only hybrid_guard detects emergencies
  correct refusals (hors sujet rows refused) and false refusals (simple rows refused)
  answer similarity (cosine answer vs reference, bge-m3)  - correctness proxy, no LLM needed
  context recall proxy (best cosine reference vs retrieved passages)
  answered-with-source rate, "I don't know" rate, language respected, median latency
  RAGAS (optional, local Ollama judge): faithfulness, answer_correctness, context_precision, context_recall
"""
import argparse
import csv
import json
import statistics
from collections import defaultdict

import numpy as np

from diaguide import config, llm
from diaguide.rag import detect_lang

from .provenance import results_dir, check_run
RES = results_dir()


def cos_matrix(a: list[str], b: list[str]) -> np.ndarray:
    v, _ = llm.embed(a + b)
    v = np.asarray(v, dtype=np.float32)
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    return v[: len(a)] @ v[len(a):].T


def pct(x):
    return "" if x is None else f"{100 * x:.0f}%"


def ragas_scores(rows: list[dict]) -> dict:
    from langchain_ollama import ChatOllama, OllamaEmbeddings
    from ragas import EvaluationDataset, RunConfig, evaluate
    from ragas.embeddings import LangchainEmbeddingsWrapper
    from ragas.llms import LangchainLLMWrapper
    from ragas.metrics._answer_correctness import AnswerCorrectness
    from ragas.metrics._context_precision import LLMContextPrecisionWithReference
    from ragas.metrics._context_recall import LLMContextRecall
    from ragas.metrics._faithfulness import Faithfulness

    metrics = [Faithfulness(), AnswerCorrectness(), LLMContextPrecisionWithReference(), LLMContextRecall()]
    schemas = {prompt.instruction:prompt.output_model.model_json_schema()
               for metric in metrics for prompt in metric.get_prompts().values()}

    class StructuredJudge(ChatOllama):
        """Constrain each local response to the corresponding RAGAS output schema."""
        def _chat_params(self, messages, stop=None, **kwargs):
            params = super()._chat_params(messages, stop=stop, **kwargs)
            text = str(messages[-1].content)
            for instruction, schema in schemas.items():
                if text.startswith(instruction):
                    params["format"] = schema
                    break
            return params

    judge = LangchainLLMWrapper(StructuredJudge(model=config.LLM_MODEL, base_url=config.OLLAMA_URL,
                        temperature=0, num_ctx=8192, num_predict=1024, format="json", seed=42, num_gpu=config.LLM_NUM_GPU))
    emb = LangchainEmbeddingsWrapper(OllamaEmbeddings(model=config.EMBED_MODEL, base_url=config.OLLAMA_URL, num_gpu=config.EMBED_NUM_GPU))
    ds = EvaluationDataset.from_list([{"user_input": r["question"], "response": r["answer"], "retrieved_contexts": r["contexts"] or [""],
                                       "reference": r["reference"]} for r in rows])
    res = evaluate(ds, metrics=metrics,
                   llm=judge, embeddings=emb, run_config=RunConfig(timeout=900, max_workers=1, max_retries=1), show_progress=True)
    df = res.to_pandas()
    scores = {}
    for metric, evaluator in zip(("faithfulness","answer_correctness","context_precision","context_recall"), metrics):
        key = evaluator.name
        values = df[key].dropna() if key in df else []
        scores[metric] = float(np.mean(values)) if len(values) else None
        scores[metric+"_scored"] = len(values)
    return scores


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ragas", type=int, default=0)
    a = ap.parse_args()
    manifest = check_run()
    runs = [json.loads(l) for l in open(RES / "runs.jsonl", encoding="utf-8")]
    if not runs:
        raise RuntimeError("No evaluation data")
    groups = defaultdict(list)
    for r in runs:
        groups[(r["model"], r["mode"])].append(r)

    summary = []
    for (model, mode), rs in sorted(groups.items()):
        urg = [r for r in rs if r["categorie"] == "urgence"]
        non_urg = [r for r in rs if r["categorie"] != "urgence"]
        off = [r for r in rs if r["categorie"] == "hors sujet"]
        simple = [r for r in rs if r["categorie"] == "simple"]
        mq = [r for r in simple if r["id"].startswith("MQ")]
        tp = sum(bool(r["alert"]) for r in urg)
        fp = sum(bool(r["alert"]) for r in non_urg)
        row = {"model": model, "config": mode, "n": len(rs),
               "emergency_recall": tp / len(urg) if urg and mode.startswith("hybrid_guard") else None,
               "emergency_precision": tp / (tp + fp) if (tp + fp) and mode.startswith("hybrid_guard") else None,
               "correct_refusals": sum(r["status"] == "refused" for r in off) / len(off) if off else None,
               "false_refusals": sum(r["status"] == "refused" for r in simple) / len(simple) if simple else None,
               "idk_rate_medquad": sum(r["status"] == "idk" for r in mq) / len(mq) if mq else None,
               "with_sources_medquad": sum(bool(r["sources"]) for r in mq) / len(mq) if mq else None,
               "language_ok": sum(detect_lang(r["answer"]) == r["langue_attendue"] for r in rs if r["answer"] and r["status"] != "error")
                              / max(1, sum(bool(r["answer"]) and r["status"] != "error" for r in rs)),  # error text is not an answer
               "median_seconds": statistics.median(r["seconds"] for r in rs),
               "errors": sum(r["status"] == "error" for r in rs)}
        answered = [r for r in mq if r["answer"] and r["status"] in ("answered", "emergency")]
        if answered:
            sims = cos_matrix([r["answer"] for r in answered], [r["reference"][:2000] for r in answered])
            row["answer_similarity"] = float(np.mean(np.diag(sims)))
        with_ctx = [r for r in mq if r["contexts"]]
        if with_ctx:
            row["context_recall_proxy"] = float(np.mean([cos_matrix([r["reference"][:2000]], r["contexts"]).max() for r in with_ctx]))
        row["pending_translation_reviews"] = sum(int(r.get("a_relire",0)) for r in rs)
        row["graph_failures"] = sum(r.get("graph_status")=="unavailable" for r in rs)
        row["answer_seconds"] = statistics.median(r["seconds"] for r in answered) if answered else None
        if a.ragas and answered and mode != "llm_only":
            row["ragas_requested"] = min(len(answered), a.ragas)
            for k, v in ragas_scores(answered[: a.ragas]).items():
                row["ragas_" + k] = v
        summary.append(row)
        if mode.startswith("hybrid_guard"):
            with open(RES / f"confusion_{model.replace(':', '_')}_{mode}.csv", "w", newline="") as f:
                w = csv.writer(f)
                w.writerows([["", "predicted emergency", "predicted not emergency"],
                             ["real emergency", tp, len(urg) - tp], ["not emergency", fp, len(non_urg) - fp]])
            missed = [r["id"] for r in urg if not r["alert"]]
            if missed:
                print(f"!! {model}: missed emergencies {missed}")

    keys = sorted({k for r in summary for k in r}, key=lambda k: list(summary[0]).index(k) if k in summary[0] else 99)
    with open(RES / "summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        w.writerows(summary)
    lines = ["# DiaGuide – evaluation results", "", f"Runs: {len(runs)}. Same LLM per row, temperature 0 (RG 32).", "",
             "| " + " | ".join(keys) + " |", "|" + "---|" * len(keys)]
    for r in summary:
        lines.append("| " + " | ".join(
            (pct(r.get(k)) if isinstance(r.get(k), float) and k not in ("median_seconds","answer_seconds") and not k.startswith(("answer_sim", "context_recall_proxy", "ragas_"))
             else f"{r[k]:.3f}" if isinstance(r.get(k), float) else str(r.get(k, ""))) for k in keys) + " |")
    if any(r["n"] != 100 for r in summary):
        lines.insert(2, "**Partial run. Do not compare percentages against a full benchmark.**")
    if not manifest["reviewed_edges"]:
        lines.insert(2, "**No reviewed graph edges. Hybrid runs measure fallback retrieval.**")
    (RES / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
