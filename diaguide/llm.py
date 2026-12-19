"""Thin Ollama client (local only, no external API)."""
from collections import OrderedDict
from hashlib import sha256
from threading import Lock
import time
import math

import requests

from . import config

# Only vectors for published source passages. Never cache questions, answers,
# classifications or generated claim embeddings across conversations.
_sources = OrderedDict()
_source_lock = Lock()
_SOURCE_LIMIT = 128


def _embedding_revision(model):
    """Resolve mutable Ollama tags. If unavailable, use a fresh batch instead."""
    try:
        response = requests.get(f"{config.OLLAMA_URL}/api/tags", timeout=1)
        response.raise_for_status()
        for item in response.json()["models"]:
            if item["name"] in (model, model + ":latest") and item.get("digest"):
                return item["digest"]
    except (requests.RequestException, ValueError, TypeError, KeyError, AttributeError):
        pass
    return None


def verification_vectors(claims, sources):
    """Preserve the ordering and full-text inputs of the claim verifier."""
    texts = [p["texte"] for p in sources]
    model = config.EMBED_MODEL
    if config.LLM_NUM_GPU != 0 or not all(p.get("chunk_id") for p in sources):
        return embed(claims + texts)[0]
    revision = _embedding_revision(model)
    if not revision:
        return embed(claims + texts)[0]
    keys = [(model, revision, config.EMBED_NUM_GPU, sha256(t.encode()).digest()) for t in texts]
    with _source_lock:
        vectors = [_sources.get(key) for key in keys]
        for key in keys:
            if key in _sources:
                _sources.move_to_end(key)
    missing = [i for i, v in enumerate(vectors) if v is None]
    batch = claims + [texts[i] for i in missing]
    fresh, _ = embed(batch, model)
    if len(fresh) != len(batch) or not fresh:
        raise ValueError("Incomplete verification batch")
    for i, vector in zip(missing, fresh[len(claims):]):
        vectors[i] = vector
    if model != config.EMBED_MODEL or _embedding_revision(model) != revision:
        raise ValueError("Embedding model changed during verification")
    with _source_lock:
        for i in missing:
            v = vectors[i]
            if len(v) == len(fresh[0]) and any(v) and all(map(math.isfinite, v)):
                _sources[keys[i]] = tuple(v)
        while len(_sources) > _SOURCE_LIMIT:
            _sources.popitem(last=False)
    return fresh[:len(claims)] + vectors


def _compute_options(gpu):
    if gpu < 0:
        return {}
    options = {"num_gpu": gpu}
    if gpu == 0 and config.CPU_THREADS > 0:
        options["num_thread"] = config.CPU_THREADS
    return options


def embed(texts: list[str], model: str | None = None) -> tuple[list[list[float]], int]:
    """Returns (vectors, prompt_eval_count)."""
    if len(texts)>16:
        groups = [embed(texts[i:i+16],model) for i in range(0,len(texts),16)]
        return [v for group,_ in groups for v in group], sum(n for _,n in groups)
    r = requests.post(f"{config.OLLAMA_URL}/api/embed", json={"model": model or config.EMBED_MODEL, "input": texts,
                      "truncate": False, "options": _compute_options(config.EMBED_NUM_GPU)}, timeout=300)
    r.raise_for_status()
    d = r.json()
    return d["embeddings"], d.get("prompt_eval_count", 0)


def chat(messages: list[dict], model: str | None = None, json_mode: bool = False, temperature: float | None = None, *, schema: dict | None = None) -> str:
    body = {
        "model": model or config.LLM_MODEL,
        "messages": messages,
        "stream": False,
        "options": {"temperature": config.LLM_TEMPERATURE if temperature is None else temperature,
                    "num_ctx": config.LLM_NUM_CTX, "seed": 42,
                    **_compute_options(config.LLM_NUM_GPU)},
    }
    body["options"]["num_predict"] = 128 if json_mode else 512
    if schema is not None:
        body["format"] = schema
    elif json_mode:
        body["format"] = "json"
    for attempt in range(3):  # Ollama can return 500 while it swaps models in memory
        r = requests.post(f"{config.OLLAMA_URL}/api/chat", json=body, timeout=600)
        if r.status_code < 500 or attempt == 2:
            break
        time.sleep(5 * (attempt + 1))
    if not r.ok:
        raise RuntimeError(f"Ollama {r.status_code}")
    return r.json()["message"]["content"]


def installed_models() -> list[str]:
    r = requests.get(f"{config.OLLAMA_URL}/api/tags", timeout=5)
    r.raise_for_status()
    return [m["name"] for m in r.json()["models"]]
