"""All tunable settings in one place (env vars override), so the evaluation can vary them."""
import os
from pathlib import Path
from . import runtime

ROOT = Path(__file__).resolve().parent.parent


def _env(name, default, cast=str):
    v = os.environ.get(name)
    return default if v is None or v == "" else cast(v)


# Data (read-only inputs produced by the data pipeline)
CHUNKS_PATH = Path(_env("DIAGUIDE_CHUNKS", str(ROOT / "data/v3/chunks.jsonl")))
INVENTORY_PATH = Path(_env("DIAGUIDE_INVENTORY", str(ROOT / "data/v3/sources_inventory.csv")))
INDEX_DIR = Path(_env("DIAGUIDE_INDEX_DIR", str(ROOT / "index-v3")))  # generated: TurboVec + BM25 + embeddings

# Services
OLLAMA_URL = _env("OLLAMA_URL", "http://localhost:11434")
NEO4J_URI = _env("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = _env("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = _env("NEO4J_PASSWORD", "")
API_URL = _env("DIAGUIDE_API_URL", "http://localhost:8000")

# Models
LLM_MODEL = _env("LLM_MODEL", "qwen2.5:7b")
LLM_CANDIDATES = _env("LLM_CANDIDATES", "mistral:7b,llama3.1:8b,qwen2.5:7b").split(",")
EMBED_MODEL = _env("EMBED_MODEL", "bge-m3")
# bge-m3 on the Intel Arc iGPU (Ollama Vulkan) returns wrong vectors (checked 2026-12-11): embed on CPU. Set -1 to let Ollama choose.
EMBED_NUM_GPU = int(_env("EMBED_NUM_GPU", "0"))
# llama3.1:8b on the Arc iGPU loops / misclassifies (checked 2026-12-11); set 0 to run the LLM on CPU. -1 lets Ollama choose.
LLM_NUM_GPU = int(_env("LLM_NUM_GPU", "0"))
# Exact-quote shortcuts and short prompts, written for the CPU. Set DIAGUIDE_COMPACT=1 to keep the same answers on a GPU.
COMPACT = _env("DIAGUIDE_COMPACT", "0") == "1"


def compact():
    return LLM_NUM_GPU == 0 or COMPACT


CPU_CAPACITY = runtime.available_cpus()
MEMORY_GIB = runtime.memory_gib()
CPU_THREADS = _env("DIAGUIDE_CPU_THREADS", runtime.threads(CPU_CAPACITY), int)
PRELOAD_MODELS = _env("DIAGUIDE_PRELOAD", "auto").lower()
LLM_TEMPERATURE = _env("LLM_TEMPERATURE", 0.0, float)  # RG 32
LLM_NUM_CTX = _env("LLM_NUM_CTX", 8192, int)

# Retrieval (RG 15, RRF)
RRF_K = _env("RRF_K", 60, int)
TOP_K_PER_RETRIEVER = _env("TOP_K_PER_RETRIEVER", 20, int)
MAX_PASSAGES = _env("MAX_PASSAGES", 5, int)
MAX_FACTS = _env("MAX_FACTS", 20, int)
PER_DOC_CAP = _env("PER_DOC_CAP", 2, int)  # 0 disables the cap; IDF Ramadan guide is 34% of chunks
# RG 14: RRF scores are rank-based (always ~1/61 for the top hit), so relevance is judged on the best cosine similarity.
MIN_SIMILARITY = _env("MIN_SIMILARITY", 0.45, float)  # tuned during evaluation
MIN_CLAIM_SIMILARITY = _env("MIN_CLAIM_SIMILARITY", 0.5, float)  # sentence vs cited passage
HISTORY_TURNS = max(1,min(64,_env("HISTORY_TURNS", 64, int)))
MODEL_KEEP_ALIVE = _env("DIAGUIDE_KEEP_ALIVE", "5m" if 0 < MEMORY_GIB < 12 else "15m")
TURBOVEC_BITS = _env("TURBOVEC_BITS", 4, int)
# Unreviewed facts are excluded from both chat and evaluation.
GRAPH_USE_UNVALIDATED = False

# Safety (RG 05, 08, 09, 20)
MAX_QUESTION_CHARS = 1000
HYPO_MGDL = 54.0
HYPER_MGDL = 250.0
VERY_HIGH_MGDL = 600.0  # alert without another sign: HAS 2025 gives >= 6 g/L for the hyperosmolar state
MAX_AUDIO_SECONDS = 60
STT_MODEL = _env("STT_MODEL", "small")
STT_MIN_CONFIDENCE = _env("STT_MIN_CONFIDENCE", -1.0, float)  # avg log-prob below this -> ask to repeat (RG 24)
PIPER_VOICES_DIR = Path(_env("PIPER_VOICES_DIR", str(ROOT / "voices")))
PIPER_VOICE = {"fr": _env("PIPER_VOICE_FR", "fr_FR-siwis-medium"), "en": _env("PIPER_VOICE_EN", "en_US-lessac-medium")}

# Admin (RG 34-35): bcrypt hash of the admin password, generated with `python -m diaguide.admin`
ADMIN_PASSWORD_HASH = _env("ADMIN_PASSWORD_HASH", "")
