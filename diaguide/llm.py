"""Thin Ollama client (local only, no external API)."""
import time

import requests

from . import config


def embed(texts: list[str], model: str | None = None) -> tuple[list[list[float]], int]:
    """Returns (vectors, prompt_eval_count)."""
    if len(texts)>16:
        groups = [embed(texts[i:i+16],model) for i in range(0,len(texts),16)]
        return [v for group,_ in groups for v in group], sum(n for _,n in groups)
    r = requests.post(f"{config.OLLAMA_URL}/api/embed", json={"model": model or config.EMBED_MODEL, "input": texts,
                      "truncate": False, **({"options": {"num_gpu": config.EMBED_NUM_GPU}} if config.EMBED_NUM_GPU >= 0 else {})}, timeout=300)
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
                    **({"num_gpu": config.LLM_NUM_GPU} if config.LLM_NUM_GPU >= 0 else {})},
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
