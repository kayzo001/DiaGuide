"""Check the corpus, saved vectors, token windows and active index together."""
from collections import Counter
import csv, json
import numpy as np
from . import config, store


def verify():
    kb = store.get_kb()
    chunks = store.load_chunks()
    vectors = np.load(store.EMB_PATH, allow_pickle=False)
    if vectors.shape != (len(chunks),kb.meta["dim"]) or not np.allclose(np.linalg.norm(vectors,axis=1),1,atol=1e-5):
        raise ValueError("Invalid embeddings")
    with config.INVENTORY_PATH.open(encoding="utf-8-sig") as src:
        expected = {r["id"]:int(r["chunks"]) for r in csv.DictReader(src,delimiter=";")}
    if expected != Counter(c["metadata"]["doc_id"] for c in chunks):
        raise ValueError("Inventory mismatch")
    end = {}
    for c in chunks:
        m = c["metadata"]
        if m["doc_id"] in end and end[m["doc_id"]]-m["token_start"]!=50:
            raise ValueError("Wrong overlap "+c["chunk_id"])
        end[m["doc_id"]] = m["token_end"]
    active = list(kb.by_vid)
    _, ids = kb.index.search(vectors[active],1)
    if not np.array_equal(ids[:,0],active):
        raise ValueError("Self-retrieval failed")
    tokens = kb.meta["tokens"]
    if len(tokens)!=len(chunks) or not all(300<=n<=500 for n in tokens):
        raise ValueError(f"Unexpected input lengths {min(tokens)} to {max(tokens)}")
    return dict(documents=len(expected),chunks=len(chunks),active=len(active),self_hits=len(active),
                min_tokens=min(tokens),max_tokens=max(tokens),overlap=50,model=kb.meta["model"],sha256=kb.meta["sha256"])


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
