"""Forge Mind — FastAPI server. Exposes /api/forge-mind/* endpoints and runs the Telegram bot."""
from __future__ import annotations
import asyncio
import base64
import logging
import mimetypes
from contextlib import asynccontextmanager
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, APIRouter, HTTPException, UploadFile, File, Form, Header, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from starlette.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

from forge_mind import orchestrator, storage, memory, tts, telegram_bot  # noqa: E402
from forge_mind.config import ADMIN_CHAT_ID, GENERATED_DIR  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start the Telegram bot as a background task
    tg_task = None
    if telegram_bot.is_enabled():
        try:
            await telegram_bot.start_polling()
            logger.info("Telegram bot started.")
        except Exception:
            logger.exception("Failed to start Telegram bot")
    yield
    # Shutdown
    try:
        await telegram_bot.stop_polling()
    except Exception:
        logger.exception("Telegram shutdown error")


app = FastAPI(title="Forge Mind", lifespan=lifespan)
api = APIRouter(prefix="/api")
fm = APIRouter(prefix="/forge-mind")


# ----- Auth helper -----
def _check_admin(chat_id: Optional[str]):
    if not ADMIN_CHAT_ID:
        return
    if str(chat_id or "") != str(ADMIN_CHAT_ID):
        raise HTTPException(status_code=401, detail="Unauthorized — admin chat_id mismatch")


# ----- Models -----

class AuthRequest(BaseModel):
    chat_id: str


class AuthResponse(BaseModel):
    ok: bool
    admin_name: str
    chat_id: str


class MessageRequest(BaseModel):
    text: str = ""
    images_base64: List[str] = Field(default_factory=list)  # list of base64 PNG/JPEG
    file_ids: List[str] = Field(default_factory=list)       # previously uploaded file ids
    want_voice: bool = False
    chat_id: str


class MessageResponse(BaseModel):
    reply: str
    intent: str
    attachments: List[dict] = Field(default_factory=list)
    audio_url: Optional[str] = None
    voice_requested: bool = False
    approval_id: Optional[str] = None
    gatekeeper_pending: bool = False


class LearnRequest(BaseModel):
    text: str
    chat_id: str


class TTSRequest(BaseModel):
    text: str
    chat_id: str


# ----- Routes -----

@api.get("/")
async def root():
    return {"service": "Forge Mind", "status": "online"}


@fm.post("/auth", response_model=AuthResponse)
async def auth(req: AuthRequest):
    _check_admin(req.chat_id)
    from forge_mind.config import ADMIN_NAME
    return AuthResponse(ok=True, admin_name=ADMIN_NAME, chat_id=req.chat_id)


@fm.post("/message", response_model=MessageResponse)
async def message(req: MessageRequest):
    _check_admin(req.chat_id)

    image_bytes_list: List[bytes] = []
    for b64 in req.images_base64:
        try:
            if "," in b64:  # strip data URL prefix
                b64 = b64.split(",", 1)[1]
            image_bytes_list.append(base64.b64decode(b64))
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid base64 image")

    file_paths: List[Path] = []
    records: List[dict] = []
    for fid in req.file_ids:
        rec = await storage.get_file(fid)
        if rec:
            p = Path(rec["path"])
            if p.exists():
                file_paths.append(p)
                records.append(rec)

    result = await orchestrator.handle_incoming(
        text=req.text,
        channel="web",
        image_bytes_list=image_bytes_list or None,
        file_paths=file_paths or None,
        uploaded_file_records=records or None,
    )

    audio_url = None
    voice_wanted = bool(req.want_voice) or bool(result.get("voice_requested"))
    settings_doc = await storage.get_settings()
    if voice_wanted and settings_doc.get("voice_enabled", True) and result.get("reply"):
        try:
            audio_path = await tts.synthesize(
                result["reply"],
                voice=settings_doc.get("voice_name", tts.DEFAULT_VOICE),
            )
            audio_url = f"/api/forge-mind/audio/{audio_path.stem}"
            # Update the last assistant message with audio_url
            # (Non-critical — we just expose the URL to the client.)
        except Exception:
            logger.exception("TTS failed in /message")

    return MessageResponse(
        reply=result["reply"],
        intent=result.get("intent", "chat"),
        attachments=result.get("attachments", []),
        audio_url=audio_url,
        voice_requested=voice_wanted,
        approval_id=result.get("approval_id"),
        gatekeeper_pending=bool(result.get("gatekeeper_pending")),
    )


@fm.post("/upload")
async def upload(
    file: UploadFile = File(...),
    chat_id: str = Form(...),
):
    _check_admin(chat_id)
    data = await file.read()
    rec = await orchestrator.save_uploaded_bytes(file.filename or "upload.bin", data)
    return rec


@fm.get("/history")
async def history(x_forge_chat_id: Optional[str] = Header(default=None), limit: int = 200):
    _check_admin(x_forge_chat_id)
    return {"messages": await storage.list_messages(limit=limit)}


@fm.get("/files")
async def files_list(x_forge_chat_id: Optional[str] = Header(default=None)):
    _check_admin(x_forge_chat_id)
    return {"files": await storage.list_files()}


@fm.get("/files/{file_id}/download")
async def files_download(file_id: str, chat_id: str):
    _check_admin(chat_id)
    rec = await storage.get_file(file_id)
    if not rec:
        raise HTTPException(status_code=404, detail="File not found")
    path = Path(rec["path"])
    if not path.exists():
        raise HTTPException(status_code=404, detail="File missing on disk")
    mime = rec.get("mime") or mimetypes.guess_type(rec["name"])[0] or "application/octet-stream"
    return FileResponse(path, media_type=mime, filename=rec["name"])


@fm.get("/memory")
async def memory_list(x_forge_chat_id: Optional[str] = Header(default=None)):
    _check_admin(x_forge_chat_id)
    return {"memories": memory.list_memories(limit=500), "count": memory.count_memories()}


@fm.post("/memory")
async def memory_add(req: LearnRequest):
    _check_admin(req.chat_id)
    mid = memory.add_memory(req.text, kind="lesson", source="web")
    return {"id": mid, "text": req.text}


@fm.delete("/memory/{mem_id}")
async def memory_del(mem_id: str, chat_id: str):
    _check_admin(chat_id)
    ok = memory.delete_memory(mem_id)
    return {"ok": ok}


@fm.get("/approvals")
async def approvals_list(x_forge_chat_id: Optional[str] = Header(default=None), status: Optional[str] = None):
    _check_admin(x_forge_chat_id)
    return {"approvals": await storage.list_approvals(status=status)}


@fm.post("/approvals/{approval_id}/decide")
async def approvals_decide(approval_id: str, decision: str, chat_id: str):
    _check_admin(chat_id)
    if decision not in ("approved", "rejected"):
        raise HTTPException(status_code=400, detail="Invalid decision")

    if decision == "approved":
        try:
            await orchestrator.execute_approval(approval_id)
        except Exception as e:
            logger.exception("execute_approval failed")
            raise HTTPException(status_code=500, detail=f"Execution failed: {e}")

    rec = await storage.decide_approval(approval_id, decision)
    if not rec:
        raise HTTPException(status_code=400, detail="Invalid decision")
    return rec


@fm.get("/settings")
async def settings_get(x_forge_chat_id: Optional[str] = Header(default=None)):
    _check_admin(x_forge_chat_id)
    return await storage.get_settings()


@fm.patch("/settings")
async def settings_patch(request: Request, x_forge_chat_id: Optional[str] = Header(default=None)):
    _check_admin(x_forge_chat_id)
    payload = await request.json()
    return await storage.update_settings(payload)


@fm.post("/tts")
async def tts_synth(req: TTSRequest):
    _check_admin(req.chat_id)
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Empty text")
    settings_doc = await storage.get_settings()
    path = await tts.synthesize(req.text, voice=settings_doc.get("voice_name", tts.DEFAULT_VOICE))
    return {"audio_url": f"/api/forge-mind/audio/{path.stem}"}


@fm.post("/transcribe")
async def transcribe(
    file: UploadFile = File(...),
    chat_id: str = Form(...),
    language: str = Form("pt"),
):
    _check_admin(chat_id)
    from forge_mind import stt as stt_mod
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty audio")
    ext = Path(file.filename or "audio.bin").suffix or ".ogg"
    try:
        text = await stt_mod.transcribe_bytes(data, source_ext=ext, language=language or "pt")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Transcription failed: {e}")
    return {"text": text}


@fm.get("/audio/{file_id}")
async def audio_get(file_id: str):
    # Public endpoint (file_id is a UUID and effectively a secret)
    from forge_mind.config import AUDIO_DIR
    path = AUDIO_DIR / f"{file_id}.mp3"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Audio not found")
    return FileResponse(path, media_type="audio/mpeg")


@fm.get("/preview/{slug}/{path:path}")
async def preview(slug: str, path: str):
    # Serve generated site previews (public, but URLs are UUID-slugged)
    base = GENERATED_DIR / slug
    target = base / path
    try:
        target.resolve().relative_to(base.resolve())
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid path")
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="Not found")
    mime = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
    return FileResponse(target, media_type=mime)


@fm.get("/stats")
async def stats(x_forge_chat_id: Optional[str] = Header(default=None)):
    _check_admin(x_forge_chat_id)
    return {
        "memory_count": memory.count_memories(),
        "file_count": len(await storage.list_files()),
        "message_count": len(await storage.list_messages(limit=1000)),
        "telegram_enabled": telegram_bot.is_enabled(),
    }


api.include_router(fm)
app.include_router(api)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
