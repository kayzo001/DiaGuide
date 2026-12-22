"""Knowledge base: chunks + TurboVec vector index + BM25 index.

TurboVec ids are uint64, so each chunk gets `vid` = its line number in chunks.jsonl (the file is
read-only, so it is stable). `chunk_id` <-> `vid` is the shared key with the Neo4j `Chunk` node (RG 27).
"""
import json
import hashlib
import re
from functools import lru_cache

import numpy as np
import turbovec
from rank_bm25 import BM25Okapi

from . import config, llm
from .emergency import normalize

EMB_PATH = config.INDEX_DIR / "embeddings.npy"
META_PATH = config.INDEX_DIR / "meta.json"
TV_PATH = config.INDEX_DIR / "chunks.tvim"
REMOVED_PATH = config.INDEX_DIR / "removed_docs.json"

_STOP = set("""le la les un une des de du d l et ou en au aux a ce ces cet cette est sont pour par sur dans avec
qui que quoi quel quelle quels quelles ne pas plus se sa son ses il elle ils elles on nous vous je j me mon ma mes
the a an and or of to in on for is are be with as by at it this that what which how do does can i my you your""".split())


def tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"\w+", normalize(text)) if t not in _STOP and len(t) > 1]


def load_chunks() -> list[dict]:
    with open(config.CHUNKS_PATH, encoding="utf-8") as f:
        chunks = [json.loads(line) for line in f if line.strip()]
    for vid, c in enumerate(chunks):
        c["vid"] = vid
        # Correct the transcribed A1C link without rewriting the checksummed corpus or index.
        m = c["metadata"]
        if m.get("doc_id")=="NIDDK_A1C_EN" and m.get("url","").endswith("/diagnostic-tests/alc-test"):
            m["url"] = m["url"].removesuffix("alc-test")+"a1c-test"
    return chunks


def removed_docs() -> set[str]:
    return set(json.loads(REMOVED_PATH.read_text())) if REMOVED_PATH.exists() else set()


def build_vector_index(vectors: np.ndarray, vids: np.ndarray) -> turbovec.IdMapIndex:
    index = turbovec.IdMapIndex(dim=vectors.shape[1], bit_width=config.TURBOVEC_BITS)
    rng = np.random.default_rng(42)
    sample = vectors[rng.choice(len(vectors), size=min(1024, len(vectors)), replace=False)]
    index.calibrate(sample)  # uniform random sample, before adding (see TurboVec docs)
    index.add_with_ids(vectors, vids.astype(np.uint64))
    return index


class KnowledgeBase:
    def __init__(self):
        removed = removed_docs()
        self.chunks = [c for c in load_chunks() if c["metadata"]["doc_id"] not in removed]
        self.by_id = {c["chunk_id"]: c for c in self.chunks}
        self.by_vid = {c["vid"]: c for c in self.chunks}
        self.meta = json.loads(META_PATH.read_text())
        if self.meta.get("sha256") != hashlib.sha256(config.CHUNKS_PATH.read_bytes()).hexdigest():
            raise RuntimeError("Stale index. Rebuild using diaguide.ingest")
        self.index = turbovec.IdMapIndex.load(str(TV_PATH))
        if len(self.index) != len(self.chunks) or len(self.by_id) != len(self.chunks):
            raise RuntimeError("Inconsistent document index")
        from .evidence import headings
        self.search_labels = {
            c["chunk_id"]: [(c["metadata"]["titre"],0.75)] + [(h,1.) for h in headings(c)]
            for c in self.chunks
        }
        self.bm25 = BM25Okapi([tokenize(c["texte"]) for c in self.chunks])

    def vector_search(self, question: str, k: int) -> list[tuple[str, float]]:
        vec, _ = llm.embed([question], self.meta["model"])
        q = np.asarray(vec, dtype=np.float32)
        scores, ids = self.index.search(q, k)
        return [(self.by_vid[int(i)]["chunk_id"], float(s)) for s, i in zip(scores[0], ids[0]) if int(i) in self.by_vid]

    def bm25_search(self, question: str, k: int) -> list[tuple[str, float]]:
        scores = self.bm25.get_scores(tokenize(question))
        top = np.argsort(scores)[::-1][:k]
        return [(self.chunks[i]["chunk_id"], float(scores[i])) for i in top if scores[i] > 0]

    def remove_document(self, doc_id: str) -> int:
        """RG 28: drop a document's chunks from TurboVec (Neo4j side: graph.remove_document)."""
        gone = [c for c in self.chunks if c["metadata"]["doc_id"] == doc_id]
        if not gone or len(gone) == len(self.chunks):
            raise ValueError("Unknown or last document")
        index = turbovec.IdMapIndex.load(str(TV_PATH))
        for c in gone:
            index.remove(c["vid"])
        if len(index) != len(self.chunks) - len(gone):
            raise RuntimeError("Index removal failed")
        temp = TV_PATH.with_suffix(".tmp")
        index.write(str(temp))
        pending = REMOVED_PATH.with_suffix(".tmp")
        pending.write_text(json.dumps(sorted(removed_docs() | {doc_id})))
        temp.replace(TV_PATH)
        pending.replace(REMOVED_PATH)
        self.__init__()
        return len(gone)


@lru_cache(maxsize=1)
def get_kb() -> KnowledgeBase:
    return KnowledgeBase()
