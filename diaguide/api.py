"""Module 6: REST API. Run: uvicorn diaguide.api:app --port 8000"""
import json
import logging
import hashlib
import threading
from pathlib import Path
import time

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from . import admin, config, graph, llm, rag, store, voice
from .emergency import voice_screen, ALERT
from typing import Literal
from pydantic import ConfigDict, StringConstraints
from typing_extensions import Annotated

logging.basicConfig(level=logging.INFO)
admin.apply_settings()
app = FastAPI(title="DiaGuide API")
FEEDBACK_PATH = config.INDEX_DIR / "feedback.jsonl"


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=5000)


class ChatIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=config.MAX_QUESTION_CHARS)]
    history: list[Turn] = Field(default_factory=list, max_length=2 * config.HISTORY_TURNS)
    voice_warning: bool = False
    mode: Literal["hybrid_guard"] = "hybrid_guard"


class TTSIn(BaseModel):
    text: str = Field(max_length=5000)
    lang: str = "fr"


class FeedbackIn(BaseModel):
    useful: bool
    status: Literal["", "answered", "idk", "refused", "emergency", "too_long"] = ""


class LoginIn(BaseModel):
    password: str = Field(max_length=72)


class ModelsIn(BaseModel):
    llm_model: str | None = None
    embed_model: str | None = None


class RelationIn(BaseModel):
    decision: Literal["valider", "rejeter"]
    reviewer: str = Field(min_length=2, max_length=100)
    evidence: str = Field(min_length=1, max_length=220)


@app.post("/chat")
def chat(body: ChatIn):
    options = {"voice_warning": True} if body.voice_warning else {}
    try:
        return rag.answer(body.question, [t.model_dump() for t in body.history], mode="hybrid_guard", **options)
    except Exception as exc:
        logging.error("Chat service failed: %s", type(exc).__name__)
        raise HTTPException(503, "Chat temporarily unavailable") from exc


@app.post("/stt")
async def stt(audio: UploadFile = File(...)):
    data = await audio.read(10_485_761)
    if len(data) > 10_485_760:
        raise HTTPException(413, "Audio too large")
    if not data:
        raise HTTPException(400, "Empty recording")
    try:
        r = voice.transcribe(data, suffix=".wav")
    except voice.AudioTooLong:
        raise HTTPException(413, "audio > 60 s (RG 20)")
    except (ValueError, OSError) as exc:
        raise HTTPException(422, "Unable to decode audio") from exc
    del data  # RG 22: nothing kept
    r["emergency"], r["uncertain_reading"] = voice_screen(r["text"])
    if not r["emergency"]:
        try:
            r["emergency"] = bool(graph.emergency_check(r["text"]))
        except Exception:
            logging.warning("Voice graph check unavailable")
    r["alert"] = ALERT[r["lang"]] if r["emergency"] else None
    return r


@app.post("/tts")
def tts(body: TTSIn):
    return Response(voice.synthesize(body.text, body.lang), media_type="audio/wav")


@app.post("/feedback")
def feedback(body: FeedbackIn):
    # RG 06: only the rating is kept, never the question or answer text
    FEEDBACK_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(FEEDBACK_PATH, "a") as f:
        f.write(json.dumps({"t": int(time.time()), "useful": body.useful, "status": body.status}) + "\n")
    return {"ok": True}


@app.get("/health")
def health():
    return {"alive": True, "clinical_review": "pending"}


@app.get("/ready")
def ready():
    state = status()
    checks = {k: v["ok"] for k,v in state.items() if isinstance(v, dict) and "ok" in v}
    if not all(checks.values()):
        raise HTTPException(503, checks)
    return checks


# ---------------- admin ----------------
def require_admin(authorization: str | None = Header(None)):
    if not authorization or not authorization.startswith("Bearer ") or not admin.check(authorization[7:]):
        raise HTTPException(401, "admin login required")


@app.post("/admin/login")
def admin_login(body: LoginIn):
    tok = admin.login(body.password) if len(body.password.encode()) <= 72 else None
    if not tok:
        time.sleep(1)  # slow down guessing
        raise HTTPException(401, "wrong password")
    return {"token": tok}


def status() -> dict:
    out = {}
    try:
        models = llm.installed_models()
        installed = set(models) | {m.removesuffix(":latest") for m in models}
        out["ollama"] = {"ok": {config.LLM_MODEL,config.EMBED_MODEL} <= installed, "models": models}
    except Exception as e:
        out["ollama"] = {"ok": False, "error": str(e)}
    out["neo4j"] = {"ok": graph.is_up()}
    try:
        kb = store.get_kb()
        out["turbovec"] = {"ok": kb.meta["model"] == config.EMBED_MODEL, "vectors": len(kb.index), "embed_model": kb.meta["model"]}
    except Exception as e:
        out["turbovec"] = {"ok": False, "error": str(e)}
    try:
        voice._whisper()
        out["stt"] = {"ok": True, "model": config.STT_MODEL}
    except Exception:
        out["stt"] = {"ok": False, "model": config.STT_MODEL}
    try:
        for lang in ("fr", "en"):
            voice._voice(lang)
        out["tts"] = {"ok": True}
    except Exception:
        out["tts"] = {"ok": False}
    if out["neo4j"]["ok"] and out["turbovec"]["ok"]:
        try:
            actual = {r["id"] for r in graph.run("MATCH (c:Chunk) RETURN c.chunk_id AS id")}
            out["neo4j"]["ok"] = actual == set(kb.by_id)
        except Exception:
            out["neo4j"]["ok"] = False
    out["clinical_review"] = "pending"
    out["maintenance"] = dict(rebuild_state)
    out["llm_model"], out["embed_model"] = config.LLM_MODEL, config.EMBED_MODEL
    return out


@app.get("/admin/status", dependencies=[Depends(require_admin)])
def admin_status():
    return status()


maintenance = threading.Lock()
rebuild_state = {"status": "idle"}


def rebuild_model(model):
    import os, subprocess, sys, tempfile
    try:
        with tempfile.TemporaryDirectory(dir=config.INDEX_DIR) as stage:
            files = ("embeddings.npy", "meta.json", "chunks.tvim")
            if store.REMOVED_PATH.exists():
                (Path(stage)/store.REMOVED_PATH.name).write_bytes(store.REMOVED_PATH.read_bytes())
            env = dict(os.environ, DIAGUIDE_INDEX_DIR=stage, EMBED_MODEL=model)
            subprocess.run([sys.executable, "-m", "diaguide.ingest", "--model", model], env=env, check=True)
            subprocess.run([sys.executable, "-m", "diaguide.verify_index"], env=env, check=True)
            swapped = []
            try:
                for name in files:
                    destination = config.INDEX_DIR/name
                    saved = Path(stage)/(name+".previous")
                    destination.replace(saved)
                    swapped.append((saved,destination))
                    (Path(stage)/name).replace(destination)
                admin.save_settings(embed_model=model)
            except Exception:
                for saved,destination in reversed(swapped):
                    saved.replace(destination)
                raise
            store.get_kb.cache_clear()
            rebuild_state["status"] = "complete"
    except Exception as exc:
        rebuild_state["status"] = "failed"
        logging.error("Index rebuild failed: %s", type(exc).__name__)
    finally:
        maintenance.release()


@app.post("/admin/models", dependencies=[Depends(require_admin)])
def admin_models(body: ModelsIn):
    installed = llm.installed_models()
    for m in (body.llm_model, body.embed_model):
        if m and m not in installed and f"{m}:latest" not in installed:
            raise HTTPException(400, f"{m} is not installed in Ollama")
    rebuild = bool(body.embed_model and body.embed_model != store.get_kb().meta["model"])
    if not maintenance.acquire(blocking=False):
        raise HTTPException(409, "Index maintenance in progress")
    try:
        if body.llm_model:
            admin.save_settings(llm_model=body.llm_model)
        if rebuild:
            rebuild_state["status"] = "running"
            threading.Thread(target=rebuild_model, args=(body.embed_model,), daemon=True).start()
        else:
            maintenance.release()
    except Exception:
        maintenance.release()
        raise
    return {"ok": True, "reindexing": rebuild}


@app.post("/admin/reload", dependencies=[Depends(require_admin)])
def admin_reload():
    if maintenance.locked():
        raise HTTPException(409, "Index maintenance in progress")
    store.get_kb.cache_clear()
    graph.refresh_cache()
    return {"ok": True}


@app.get("/admin/documents", dependencies=[Depends(require_admin)])
def admin_documents():
    kb = store.get_kb()
    docs = {}
    for c in kb.chunks:
        m = c["metadata"]
        d = docs.setdefault(m["doc_id"], {k: m[k] for k in ("doc_id", "organisme", "titre", "annee", "langue", "url", "licence")} | {"chunks": 0})
        d["chunks"] += 1
    return sorted(docs.values(), key=lambda d: d["doc_id"])


@app.delete("/admin/documents/{doc_id}", dependencies=[Depends(require_admin)])
def admin_delete_document(doc_id: str):
    if not maintenance.acquire(blocking=False):
        raise HTTPException(409, "Index maintenance in progress")
    try:
        kb = store.get_kb()
        ids = {c["metadata"]["doc_id"] for c in kb.chunks}
        if doc_id not in ids or len(ids) <= 1:
            raise HTTPException(409, "Unknown or last document")
        graph.remove_document(doc_id)
        n = kb.remove_document(doc_id)
    finally:
        maintenance.release()
    return {"removed_chunks": n}


@app.get("/admin/relations", dependencies=[Depends(require_admin)])
def admin_relations(limit: int = 50, rel_type: str | None = None):
    rows = graph.pending_relations(min(max(1, limit), 50), rel_type)
    kb = store.get_kb()
    for row in rows:
        row["passages"] = {k: kb.by_id[k]["texte"] for k in row["chunks"] if k in kb.by_id}
    return rows


@app.post("/admin/relations/{rel_id}", dependencies=[Depends(require_admin)])
def admin_relation(rel_id: str, body: RelationIn):
    if body.decision not in ("valider", "rejeter"):
        raise HTTPException(400, "decision: valider | rejeter")
    try:
        graph.set_relation(rel_id, body.decision, body.reviewer, body.evidence)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    graph.refresh_cache()
    return {"ok": True}


@app.get("/admin/graph-stats", dependencies=[Depends(require_admin)])
def admin_graph_stats():
    return graph.stats()


@app.get("/admin/feedback", dependencies=[Depends(require_admin)])
def admin_feedback():
    rows = [json.loads(l) for l in open(FEEDBACK_PATH)] if FEEDBACK_PATH.exists() else []
    return {"total": len(rows), "useful": sum(r["useful"] for r in rows)}


@app.post("/admin/logout")
def logout(authorization: str = Header(), _: None = Depends(require_admin)):
    admin.logout(authorization[7:])
    return {"ok": True}


@app.post("/admin/submissions", dependencies=[Depends(require_admin)])
async def submit_document(document: UploadFile = File(...)):
    """Quarantine text for manual editorial, source and license review. Never auto-index it."""
    payload = await document.read(2_000_001)
    if len(payload) > 2_000_000:
        raise HTTPException(413, "Max 2 MB")
    try:
        text = payload.decode("utf-8-sig")
    except UnicodeError:
        raise HTTPException(422, "UTF-8 required")
    if not text.strip() or "\x00" in text or not (document.filename or "").lower().endswith((".md",".txt")):
        raise HTTPException(422, "Plain text or Markdown required")
    key = hashlib.sha256(payload).hexdigest()
    folder = config.INDEX_DIR / "pending"
    folder.mkdir(parents=True,exist_ok=True)
    (folder / (key+".txt")).write_bytes(payload)
    return {"sha256": key, "state": "pending"}


# Review records are distinct from deployment of clinical facts.
from . import medical


class MedicalDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    version: str = Field(pattern="^[a-f0-9]{64}$")
    seq: int = Field(ge=0)
    name: str = Field(min_length=3,max_length=120)
    qualification: str = Field(min_length=3,max_length=160)
    statement: str = Field(min_length=5,max_length=1800)
    reference: str = Field(min_length=3,max_length=350)
    reason: str = Field(min_length=8,max_length=2000)
    state: Literal["Approuvé","Rejeté","À préciser"]
    source: str = Field(min_length=2,max_length=240)
    confirmed: Literal[True]


@app.get("/admin/medical", dependencies=[Depends(require_admin)])
def medical_queue():
    return medical.queue()


@app.get("/admin/medical-history", dependencies=[Depends(require_admin)])
def medical_history():
    return medical.history()


@app.get("/admin/medical/{case_id}", dependencies=[Depends(require_admin)])
def medical_case(case_id: str):
    try:
        return medical.detail(case_id)
    except KeyError:
        raise HTTPException(404,"Dossier introuvable")


@app.post("/admin/medical/{case_id}", dependencies=[Depends(require_admin)])
def medical_vote(case_id: str, body: MedicalDecision):
    try:
        return medical.decide(case_id,body.model_dump())
    except KeyError:
        raise HTTPException(404,"Dossier introuvable")
    except ValueError as exc:
        raise HTTPException(409,str(exc)) from exc

from . import conflicts


class ConflictDecision(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    version: str=Field(pattern="^[a-f0-9]{64}$")
    seq: int=Field(ge=0,strict=True)
    name: str=Field(min_length=3,max_length=120)
    qualification: str=Field(min_length=3,max_length=160)
    reference: str=Field(min_length=3,max_length=500)
    reason: str=Field(min_length=8,max_length=2000)
    state: Literal["À préciser","Conflit confirmé","Contextes distincts","Compatibles","Faux positif"]
    confirmed: bool=Field(strict=True)


@app.get("/admin/conflicts",dependencies=[Depends(require_admin)])
def conflict_queue():
    return conflicts.queue()


@app.get("/admin/conflicts/{cid}",dependencies=[Depends(require_admin)])
def conflict_detail(cid:str):
    try:
        return conflicts.detail(cid)
    except KeyError:
        raise HTTPException(404,"Comparaison indisponible ou source retirée.")


@app.post("/admin/conflicts/{cid}",dependencies=[Depends(require_admin)])
def conflict_decision(cid:str,body:ConflictDecision):
    if not body.confirmed:
        raise HTTPException(422,"Confirmation médicale requise.")
    if not maintenance.acquire(blocking=False):
        raise HTTPException(409,"Maintenance en cours.")
    try:
        return conflicts.decide(cid,body.model_dump())
    except KeyError:
        raise HTTPException(409,"Comparaison indisponible ou source retirée.")
    except ValueError as exc:
        raise HTTPException(409,str(exc)) from exc
    finally:
        maintenance.release()
