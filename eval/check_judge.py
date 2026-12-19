"""Run a local judge compatibility check against one completed evaluation example."""
import json
from diaguide import config
from .report import ragas_scores
from .provenance import results_dir


def main():
    if not (results_dir() / "runs.jsonl").exists():
        raise SystemExit("Run eval.run_eval first using the same DIAGUIDE_RUN.")
    with (results_dir()/"runs.jsonl").open(encoding="utf8") as src:
        rows=(r for r in map(json.loads,src) if r["mode"]=="hybrid_guard" and r["model"]=="qwen2.5:7b"
              and r["status"]=="answered" and r["id"].startswith("MQ") and r["contexts"])
        row=min(rows,key=lambda r:len(r["reference"])+len(r["answer"]),default=None)
        if row is None:
            raise SystemExit("No eligible Qwen hybrid_guard answer in this run.")
    result={"scope":"Compatibility check only", "id":row["id"],"model":row["model"],
            "judge":config.LLM_MODEL,"num_gpu":config.LLM_NUM_GPU,"scores":ragas_scores([row])}
    print(json.dumps(result,indent=2))
    (results_dir()/"judge_smoke.json").write_text(json.dumps(result,indent=2),encoding="utf8")


if __name__=="__main__":
    main()
