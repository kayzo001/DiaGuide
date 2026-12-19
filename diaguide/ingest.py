"""Module 1: embed chunks with bge-m3 (Ollama), build the TurboVec index, print corpus stats.

Usage: python -m diaguide.ingest [--model bge-m3]   (changing the model rebuilds everything, RG 36)
The chunks are already cleaned and split by the data pipeline (step3): no re-chunking here.
"""
import argparse
import hashlib
import json
import time
from collections import Counter

import numpy as np

from . import config, llm, store


def embed_all(chunks, model):
    vecs, tokens = [], []
    t0 = time.time()
    for i, c in enumerate(chunks):
        v, n = llm.embed([c["text"]], model)  # one at a time to log the real token count per chunk
        vecs.append(v[0])
        tokens.append(n)
        if i % 100 == 0:
            print(f"  embedded {i}/{len(chunks)}  ({time.time() - t0:.0f}s)", flush=True)
    v = np.asarray(vecs, dtype=np.float32)
    return v / np.linalg.norm(v, axis=1, keepdims=True), tokens


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=config.EMBED_MODEL)
    ap.add_argument("--reuse", action="store_true", help="reuse saved embeddings, only rebuild the index")
    args = ap.parse_args()
    config.INDEX_DIR.mkdir(parents=True, exist_ok=True)

    chunks = store.load_chunks()
    digest = hashlib.sha256(config.CHUNKS_PATH.read_bytes()).hexdigest()
    if args.reuse and store.EMB_PATH.exists():
        old = json.loads(store.META_PATH.read_text())
        if old.get("sha256") != digest or old["model"] != args.model:
            raise ValueError("Embedding source mismatch")
        vectors = np.load(store.EMB_PATH)
        tokens = json.loads(store.META_PATH.read_text())["tokens"]
    else:
        vectors, tokens = embed_all(chunks, args.model)
        if not np.isfinite(vectors).all():
            raise ValueError("Invalid embeddings")
        np.save(store.EMB_PATH, vectors)
    store.META_PATH.write_text(json.dumps({"sha256": digest, "model": args.model, "dim": int(vectors.shape[1]), "count": len(chunks), "tokens": tokens}))

    index = store.build_vector_index(vectors, np.array([c["vid"] for c in chunks]))
    removed = store.removed_docs()
    for c in chunks:
        if c["metadata"]["doc_id"] in removed:
            index.remove(c["vid"])
    index.write(str(store.TV_PATH))


    # sanity check: each chunk must find itself first
    active = [c["vid"] for c in chunks if c["metadata"]["doc_id"] not in removed]
    _, ids = index.search(vectors[active], 1)
    self_hit = float(np.mean(ids[:, 0] == active))

    docs = Counter(c["metadata"]["doc_id"] for c in chunks)
    langs = Counter(c["metadata"]["langue"] for c in chunks)
    t = np.array(tokens)
    print(f"\nModel {args.model}, dim {vectors.shape[1]}, TurboVec {config.TURBOVEC_BITS}-bit, {len(index)} vectors, self-hit@1 {self_hit:.0%}")
    print(f"Documents: {len(docs)}  Chunks: {len(chunks)}  By language: {dict(langs)}")
    print("Real tokens (bge-m3 prompt_eval_count): min %d  p10 %d  median %d  p90 %d  max %d" % (
        t.min(), np.percentile(t, 10), np.median(t), np.percentile(t, 90), t.max()))
    print(f"  in 300-500: {np.mean((t >= 300) & (t <= 500)):.0%}   <300: {np.mean(t < 300):.0%}   >500: {np.mean(t > 500):.0%}")
    print("Chunks per document:")
    for d, n in docs.most_common():
        print(f"  {d:28s} {n:4d}  ({n / len(chunks):.0%})")


if __name__ == "__main__":
    main()
