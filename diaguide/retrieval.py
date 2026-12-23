"""Module 3: hybrid retrieval = TurboVec (meaning) + BM25 (keywords) + Neo4j (relations), fused with RRF."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

_search = ThreadPoolExecutor(max_workers=4, thread_name_prefix="retrieval")

from . import config, graph, evidence, comparison, terminology
from .store import get_kb


def rrf(ranked_lists: list[list[str]], k: int) -> list[tuple[str, float]]:
    scores = defaultdict(float)
    for lst in ranked_lists:
        for rank, cid in enumerate(lst, 1):
            scores[cid] += 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda x: (-x[1], x[0]))


def cap_per_doc(ranked: list[tuple[str, float]], by_id: dict, cap: int, n: int) -> list[tuple[str, float]]:
    """Max `cap` passages per document first (IDF Ramadan guide = 34% of chunks), then free slots are filled with
    the next best passages, so a question only one document answers still gets n passages. cap=0 disables it."""
    out, per_doc = [], defaultdict(int)
    for cid, s in ranked:
        d = by_id[cid]["metadata"]["doc_id"]
        if cap and per_doc[d] >= cap:
            continue
        per_doc[d] += 1
        out.append((cid, s))
        if len(out) == n:
            return out
    chosen = {c for c, _ in out}
    out += [(c, s) for c, s in ranked if c not in chosen][: n - len(out)]
    return sorted(out, key=lambda x: -x[1])


def retrieve(question: str, mode: str = "hybrid", per_doc_cap: int | None = None) -> dict:
    """mode: 'vector' (TurboVec only) or 'hybrid'. Returns passages (<= MAX_PASSAGES), facts (<= MAX_FACTS),
    best_similarity (cosine of the best vector hit, used for the 'I don't know' threshold, RG 14)."""
    kb = get_kb()
    k = config.TOP_K_PER_RETRIEVER
    query=comparison.subject(question) if mode=="hybrid" and comparison.explicit(question) else question
    lists, facts, graph_hits, bm = [], [], [], []
    graph_status = "unused"
    if mode == "hybrid":
        vector_task = _search.submit(kb.vector_search, terminology.bilingual(query), k)
        graph_task = _search.submit(graph.graph_retrieve, question, config.MAX_FACTS, k)
        bm = kb.bm25_search(query, k)
        lists.append([c for c, _ in bm])
        if comparison.explicit(question):
            # Per-publisher term search avoids losing a guideline below the global cutoff.
            wanted=comparison.requested(question)
            if wanted:
                pool=kb.bm25_search(query,len(kb.by_id))
                for org in wanted:
                    lists.append([cid for cid,_ in pool if comparison.publisher(kb.by_id[cid])==org][:k])
        groups = evidence.concepts(query)
        labels = evidence.heading_hits(kb,groups,k)
        if labels:
            lists.append([c for c,_ in labels])
        aliases = evidence.expanded(groups)
        if aliases:
            alternatives = kb.bm25_search(aliases, k)
            lists.append([c for c, _ in alternatives])
        try:
            facts, graph_hits = graph_task.result()
            graph_status = "available"
        except Exception:  # Neo4j down: degrade to vector + BM25
            graph_status = "unavailable"
            facts, graph_hits = [], []
        lists.append([c for c, _ in graph_hits if c in kb.by_id])
    vec = vector_task.result() if mode == "hybrid" else kb.vector_search(query, k)
    lists.insert(0, [c for c, _ in vec])
    fused = rrf(lists, config.RRF_K)
    if mode == "hybrid" and groups:
        # Keep semantic and lexical leaders, then favor coherent local matches.
        boosts = dict(labels)
        fused = [(cid, score + (evidence.relevance(kb.by_id[cid], groups)+boosts.get(cid,0)) / (config.RRF_K+1))
                 for cid, score in fused]
        fused.sort(key=lambda pair: -pair[1])
    # RRF can discard the best lexical hit when unrelated pages have two low ranks.
    # Preserve one leader per channel, while retaining document diversity.
    if bm and vec and len(fused) > config.MAX_PASSAGES:
        heads = (vec[0][0], bm[0][0])
        fused.sort(key=lambda pair: pair[0] not in heads)
    if mode=='hybrid':
        fused=comparison.diversity(question,fused,kb.by_id)
    cap = config.PER_DOC_CAP if per_doc_cap is None else per_doc_cap
    top = cap_per_doc(fused, kb.by_id, cap, config.MAX_PASSAGES)
    return {
        "graph_status": graph_status,
        "passages": [dict(kb.by_id[c], score=s) for c, s in top],
        "facts": facts[: config.MAX_FACTS],
        "best_similarity": vec[0][1] if vec else 0.0,
        "lists": {"vector": [c for c, _ in vec][:5], "bm25": [c for c, _ in bm][:5], "graph": [c for c, _ in graph_hits][:5]},
    }
