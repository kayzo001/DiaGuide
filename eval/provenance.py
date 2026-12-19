"""Keep experiments isolated from the original report and from incompatible prior runs."""
import hashlib
import json
import os
import platform
import re
import requests
from diaguide import config, graph, store


def results_dir():
    name = os.environ.get("DIAGUIDE_RUN", "development")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}",name):
        raise ValueError("Invalid run name")
    return config.ROOT / "results" / "v3" / name


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def snapshot():
    root = config.ROOT
    models = requests.get(config.OLLAMA_URL+"/api/tags",timeout=10)
    models.raise_for_status()
    active = graph.run("MATCH (s)-[r]->(t) WHERE r.valide=true AND r.reviewer IS NOT NULL "
                       "RETURN s.key AS s,type(r) AS rel,t.key AS t,r.evidence AS evidence,r.sens AS sense,"
                       "s.valeur_mgdl AS value ORDER BY s,rel,t,evidence")
    kb = store.get_kb()
    expected = {c["chunk_id"] for c in kb.chunks}
    if expected != {r["id"] for r in graph.run("MATCH (c:Chunk) RETURN c.chunk_id AS id")}:
        raise RuntimeError("Graph and index do not match")
    return {"source": {str(p.relative_to(root)):digest(p) for d in ["diaguide","eval"] for p in sorted((root/d).glob("*.py"))},
            "corpus":digest(config.CHUNKS_PATH),"testset":digest(root/"testset/test_100.csv"),
            "index":digest(store.TV_PATH),"graph":hashlib.sha256(json.dumps(active,sort_keys=True).encode()).hexdigest(),
            "reviewed_edges":len(active),"experimental_relations":False,
            "models":{r["name"]:r["digest"] for r in models.json()["models"]},
            "platform":platform.platform(),"python":platform.python_version(),"cpu":platform.processor(),
            "settings":{k:getattr(config,k) for k in ("MIN_SIMILARITY","MIN_CLAIM_SIMILARITY","PER_DOC_CAP",
            "LLM_TEMPERATURE","LLM_NUM_CTX","LLM_NUM_GPU","EMBED_NUM_GPU","EMBED_MODEL","RRF_K","MAX_PASSAGES",
            "TOP_K_PER_RETRIEVER","MAX_FACTS","HYPO_MGDL","HYPER_MGDL","LLM_MODEL")}}


def check_run():
    folder=results_dir()
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/"manifest.json"
    current=snapshot()
    if path.exists():
        if json.loads(path.read_text(encoding="utf8")) != current:
            raise RuntimeError("Run inputs changed. Select a fresh DIAGUIDE_RUN.")
    else:
        if (folder/"runs.jsonl").exists():
            raise RuntimeError("Missing provenance. Select a fresh DIAGUIDE_RUN.")
        path.write_text(json.dumps(current,indent=2),encoding="utf8")
    return current
