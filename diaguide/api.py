"""Module 6: REST API. Run: uvicorn diaguide.api:app --port 8000"""
import json
import logging
import os
import hashlib
import threading
from pathlib import Path
from contextlib import asynccontextmanager
import time

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile, Request
from fastapi.concurrency import run_in_threadpool
import asyncio
from concurrent.futures import CancelledError
from fastapi.responses import Response, StreamingResponse
from . import progress
from pydantic import BaseModel, Field

from . import admin, config, graph, llm, rag, store, voice
from typing import Literal
from pydantic import ConfigDict, StringConstraints
from typing_extensions import Annotated

logging.basicConfig(level=logging.INFO)
admin.apply_settings()
REVIEW_ONLY = os.getenv("DIAGUIDE_REVIEW_ONLY") == "1"


def _warm_start():
    try:
        llm.preload()
    except Exception as exc:
        logging.warning("Model preload unavailable (%s). Loading on demand.",type(exc).__name__)


@asynccontextmanager
async def lifespan(app):
    if not REVIEW_ONLY:
        threading.Thread(target=_warm_start, daemon=True, name="model-preload").start()
    yield


app = FastAPI(title="DiaGuide API",lifespan=lifespan)
FEEDBACK_PATH = config.INDEX_DIR / "feedback.jsonl"


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=5000)


class ChatIn(BaseModel):
    style: Literal["simple","standard","detailed"] = "standard"
    model_config = ConfigDict(extra="forbid")
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=config.MAX_QUESTION_CHARS)]
    history: list[Turn] = Field(default_factory=list, max_length=2 * config.HISTORY_TURNS)
    voice_warning: bool = False
    mode: Literal["hybrid_guard"] = "hybrid_guard"


class TTSIn(BaseModel):
    text: str = Field(max_length=5000)
    lang: str = "fr"
    rate: float = Field(default=1.0, ge=0.75, le=1.25)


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


@app.get("/chat-config")
def chat_config():
    return {"turns": config.HISTORY_TURNS, "limit": config.MAX_QUESTION_CHARS, "progress": True}


@app.post("/chat")
def chat(body: ChatIn):
    options = {"voice_warning": True} if body.voice_warning else {}
    if body.style != "standard":
        options["style"] = body.style
    try:
        from .page_preview import attach_previews
        return attach_previews(rag.answer(body.question, [t.model_dump() for t in body.history], mode="hybrid_guard", **options))
    except CancelledError:
        raise
    except Exception as exc:
        logging.error("Chat service failed: %s", type(exc).__name__)
        raise HTTPException(503, "Chat temporarily unavailable") from exc


@app.post("/chat-stream")
def chat_stream(body: ChatIn):
    async def events():
        loop = asyncio.get_running_loop()
        queue = asyncio.Queue()
        stopped = threading.Event()

        def report(name):
            if stopped.is_set():
                return False
            if name:
                loop.call_soon_threadsafe(queue.put_nowait, {"stage": name})
            return True

        def run():
            token = progress.listener.set(report)
            try:
                progress.stage()
                event = {"result": chat(body)}
            except CancelledError:
                return
            except Exception:
                event = {"error": "unavailable"}
            finally:
                progress.listener.reset(token)
            if not stopped.is_set():
                loop.call_soon_threadsafe(queue.put_nowait, event)

        worker = loop.run_in_executor(None, run)
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=2)
                except asyncio.TimeoutError:
                    # Detect disconnects even while the model ingests a long prompt.
                    if worker.done() and queue.empty():
                        yield '{"error":"unavailable"}\n'
                        break
                    yield '{}\n'
                    continue
                yield json.dumps(event, ensure_ascii=False) + "\n"
                if "stage" not in event:
                    break
        finally:
            stopped.set()
            worker.cancel()

    return StreamingResponse(events(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store"})


@app.post("/stt")
async def stt(audio: UploadFile = File(...), language: Literal["auto","fr","en"] = Form("auto")):
    data = await audio.read(10_485_761)
    await audio.close()
    if len(data) > 10_485_760:
        raise HTTPException(413, "Audio too large")
    if not data:
        raise HTTPException(400, "Empty recording")
    try:
        r = await run_in_threadpool(voice.transcribe,data,language=language)
    except voice.AudioTooLong:
        raise HTTPException(413, "audio > 60 s (RG 20)")
    except (ValueError, OSError) as exc:
        raise HTTPException(422, "Unable to decode audio") from exc
    del data  # RG 22: nothing kept
    screened = await run_in_threadpool(voice.screen,r,graph.emergency_check)
    return Response(json.dumps(screened),media_type="application/json",headers={"Cache-Control":"no-store"})


@app.post("/tts")
def tts(body: TTSIn):
    return Response(voice.synthesize(body.text, body.lang, body.rate), media_type="audio/wav",
                    headers={"Cache-Control":"no-store"})


class PageRequest(BaseModel):
    kind: Literal["original", "local"] = "original"
    preview_key: str = Field(pattern="^[a-f0-9]{64}$")
    chunk_id: str = Field(min_length=1,max_length=160)
    page: int = Field(ge=1,le=10000)
    excerpt: str = Field(min_length=12,max_length=5000)


@app.post("/source-page")
def source_page(body: PageRequest):
    from .page_preview import preview, signature
    from secrets import compare_digest
    if not compare_digest(body.preview_key, signature(body.chunk_id, body.excerpt, body.kind)):
        raise HTTPException(404,"Expired preview")
    result=preview(body.chunk_id,body.page,body.excerpt,body.kind)
    if not result:
        raise HTTPException(404,"No matching local page")
    return Response(json.dumps(result),media_type="application/json",headers={"Cache-Control":"no-store"})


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
REVIEW_ROUTES = frozenset({
    "/admin/session", "/admin/logout", "/admin/medical", "/admin/medical-history",
    "/admin/medical/{case_id}", "/admin/conflicts", "/admin/conflicts/{cid}",
})


def require_admin(request: Request, authorization: str | None = Header(None)):
    if not authorization or not authorization.startswith("Bearer ") or not admin.check(authorization[7:]):
        raise HTTPException(401, "admin login required")
    if REVIEW_ONLY and request.scope["route"].path not in REVIEW_ROUTES:
        raise HTTPException(403, "Instance réservée à la revue médicale.")


@app.get("/admin/session", dependencies=[Depends(require_admin)])
def admin_session():
    return {"review_only": REVIEW_ONLY}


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

from . import conflicts, publication, references
from pydantic import SecretStr


class ReleaseDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    version: str = Field(pattern="^[a-f0-9]{64}$")
    seq: int = Field(ge=1)
    rev: int = Field(ge=0)
    operator: str = Field(min_length=3,max_length=120)
    reference: str = Field(min_length=8,max_length=350)
    action: Literal["Publier","Retirer"]
    confirmed: Literal[True]
    password: SecretStr


@app.get("/admin/editions", dependencies=[Depends(require_admin)])
def edition_register():
    return references.register()


@app.get("/admin/releases/{case_id}", dependencies=[Depends(require_admin)])
def release_history(case_id: str):
    return publication.history(case_id)


@app.post("/admin/releases/{case_id}", dependencies=[Depends(require_admin)])
def release_case(case_id: str, body: ReleaseDecision):
    if not publication.authorized(body.password.get_secret_value()):
        raise HTTPException(403,"Publication désactivée ou mot de passe incorrect.")
    try:
        return publication.change(case_id,body.model_dump(exclude={"password"}))
    except KeyError:
        raise HTTPException(404,"Dossier introuvable")
    except ValueError as exc:
        raise HTTPException(409,str(exc)) from exc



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
