"""Run python -m eval.check_heading_search with the active index.

Self-retrieval smoke check only. Queries are literal headings in the index.
It isolates keyword and heading ranking without model, vector or graph calls.
These counts do not measure medical validity or the chatbot's answer rate.
"""
from unittest.mock import patch

from diaguide import config, evidence, retrieval, store


def main():
    kb = store.get_kb()
    queries = {}
    for passage in kb.chunks:
        for title in evidence.headings(passage):
            if title.lower().startswith(("what ", "why ", "how ", "when ", "which ", "comment ", "quels ")):
                queries.setdefault(title, set()).add(passage["chunk_id"])

    limit = config.MAX_PASSAGES
    with patch.object(kb, "vector_search", return_value=[]), patch.object(
        retrieval.graph, "graph_retrieve", return_value=([], [])
    ):
        for name in ("BM25", "BM25 + bilingual expansion + headings"):
            first = found = 0
            for question, targets in queries.items():
                if name == "BM25":
                    hits = kb.bm25_search(question, config.TOP_K_PER_RETRIEVER)
                    top = retrieval.cap_per_doc(hits, kb.by_id, config.PER_DOC_CAP, limit)
                    ids = [cid for cid, _ in top]
                else:
                    ids = [p["chunk_id"] for p in retrieval.retrieve(question)["passages"]]
                first += bool(targets.intersection(ids[:1]))
                found += bool(targets.intersection(ids))
            print(f"{name} | first {first}/{len(queries)} | top {limit} {found}/{len(queries)}")


if __name__ == "__main__":
    main()
