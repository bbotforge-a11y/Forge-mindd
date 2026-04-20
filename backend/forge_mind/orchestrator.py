"""Core orchestrator — receives a message (text + optional images/files) and decides how to respond.
Shared by both web API and Telegram bot."""
from __future__ import annotations
import logging
import shutil
import uuid
from pathlib import Path
from typing import Dict, Any, List, Optional

from . import storage, memory
from .ai import chat_send
from .config import UPLOADS_DIR, SYSTEM_PROMPT
from .files import extract_any
from .generator import generate_discord_bot, generate_site
from .intent import detect_intent, wants_voice_reply

logger = logging.getLogger(__name__)

SESSION_ID = "forge-mind-main"


async def _build_context_prompt(user_text: str) -> str:
    mems = memory.search_memories(user_text, top_k=4)
    mem_block = ""
    if mems:
        lines = [f"- {m['text']}" for m in mems]
        mem_block = "\n\nMemórias relevantes de longo prazo:\n" + "\n".join(lines)

    turns = await storage.recent_turns(limit=8)
    hist = []
    for t in turns:
        prefix = "Dono" if t["role"] == "user" else "Forge Mind"
        txt = (t.get("text") or "").strip()
        if txt:
            hist.append(f"{prefix}: {txt[:500]}")
    hist_block = ""
    if hist:
        hist_block = "\n\nConversa recente:\n" + "\n".join(hist[-6:])

    return SYSTEM_PROMPT + mem_block + hist_block


async def handle_incoming(
    text: str,
    channel: str = "web",
    image_bytes_list: Optional[List[bytes]] = None,
    file_paths: Optional[List[Path]] = None,
    uploaded_file_records: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Process an incoming user message. Returns dict with reply text + optional attachments."""
    text = (text or "").strip()
    intent = detect_intent(text)
    attachments_meta: List[Dict[str, Any]] = []
    generated_files: List[Dict[str, Any]] = []

    # Save user message
    user_attachments = []
    if uploaded_file_records:
        for fr in uploaded_file_records:
            user_attachments.append({"kind": "file", "file_id": fr["id"], "name": fr["name"]})
    if image_bytes_list:
        user_attachments.append({"kind": "images", "count": len(image_bytes_list)})
    await storage.save_message(
        role="user",
        text=text,
        channel=channel,
        attachments=user_attachments,
        meta={"intent": intent.kind},
    )

    # 1) Learning intent → memorize and acknowledge
    if intent.kind == "learn" and intent.cleaned_text:
        mem_id = memory.add_memory(intent.cleaned_text, kind="lesson", source=channel)
        reply_text = f"Anotado. ✅ Memorizei: \"{intent.cleaned_text[:180]}\""
        await storage.save_message(role="assistant", text=reply_text, channel=channel, meta={"memory_id": mem_id})
        return {"reply": reply_text, "attachments": [], "intent": "learn", "memory_id": mem_id}

    # Build extracted file context (if any files were uploaded in this turn)
    file_context_parts: List[str] = []
    if file_paths:
        for p in file_paths:
            try:
                content, kind = extract_any(p)
                file_context_parts.append(f"Arquivo: {p.name} (tipo: {kind})\n---\n{content}\n---")
            except Exception as e:
                file_context_parts.append(f"Arquivo: {p.name} -> falha: {e}")

    # 2) Generation intents (Discord bot / site)
    if intent.kind == "generate_discord":
        result = await generate_discord_bot(description=text + ("\n\n" + "\n\n".join(file_context_parts) if file_context_parts else ""), session_id=SESSION_ID)
        if result.get("ok"):
            zip_path = Path(result["zip_path"])
            rec = await storage.save_file_record(
                name=result["zip_name"],
                path=str(zip_path),
                size=zip_path.stat().st_size,
                kind="generated",
                mime="application/zip",
                meta={"generator": "discord_bot", "files": result["files"]},
            )
            generated_files.append(rec)
            reply_text = f"Pronto. Gerei o bot de Discord com {len(result['files'])} arquivo(s). Baixe o ZIP: **{result['zip_name']}**.\n\nArquivos:\n" + "\n".join(f"- {f['name']}" for f in result["files"])
        else:
            reply_text = f"Tentei gerar o bot de Discord, mas não consegui extrair arquivos da resposta da LLM. Cru:\n\n{result.get('raw','')[:1200]}"
        await storage.save_message(role="assistant", text=reply_text, channel=channel, attachments=[{"kind": "file", "file_id": f["id"], "name": f["name"]} for f in generated_files], meta={"intent": "generate_discord"})
        return {"reply": reply_text, "attachments": generated_files, "intent": "generate_discord"}

    if intent.kind == "generate_site":
        result = await generate_site(description=text + ("\n\n" + "\n\n".join(file_context_parts) if file_context_parts else ""), session_id=SESSION_ID)
        if result.get("ok"):
            zip_path = Path(result["zip_path"])
            rec = await storage.save_file_record(
                name=result["zip_name"],
                path=str(zip_path),
                size=zip_path.stat().st_size,
                kind="generated",
                mime="application/zip",
                meta={"generator": "site", "files": result["files"], "preview_url": result.get("preview_url")},
            )
            generated_files.append(rec)
            preview = f"\n\nPrévia disponível em: {result['preview_url']}" if result.get("preview_url") else ""
            reply_text = f"Pronto. Gerei o site com {len(result['files'])} arquivo(s). Baixe o ZIP: **{result['zip_name']}**.{preview}"
        else:
            reply_text = f"Tentei gerar o site, mas não consegui extrair arquivos. Cru:\n\n{result.get('raw','')[:1200]}"
        await storage.save_message(role="assistant", text=reply_text, channel=channel, attachments=[{"kind": "file", "file_id": f["id"], "name": f["name"]} for f in generated_files], meta={"intent": "generate_site"})
        return {"reply": reply_text, "attachments": generated_files, "intent": "generate_site"}

    # 3) Voice / chat / generate_code → regular LLM reply (with images/files context)
    prompt = await _build_context_prompt(text)

    user_text_for_llm = text
    if file_context_parts:
        user_text_for_llm += "\n\nConteúdo dos arquivos enviados:\n\n" + "\n\n".join(file_context_parts)

    # For images, pass bytes directly. Files already extracted as text (don't also pass as file content).
    reply_text = await chat_send(
        session_id=SESSION_ID,
        text=user_text_for_llm,
        image_bytes_list=image_bytes_list,
        system_override=prompt,
    )

    # Record assistant message
    await storage.save_message(role="assistant", text=reply_text, channel=channel, meta={"intent": intent.kind})

    return {
        "reply": reply_text,
        "attachments": [],
        "intent": intent.kind,
        "voice_requested": intent.kind == "voice" or wants_voice_reply(text),
    }


async def save_uploaded_bytes(filename: str, data: bytes, kind: str = "upload") -> Dict[str, Any]:
    """Persist a binary blob on disk and register it in the files vault."""
    safe_name = Path(filename).name or f"file-{uuid.uuid4().hex[:8]}"
    unique = f"{uuid.uuid4().hex[:8]}-{safe_name}"
    path = UPLOADS_DIR / unique
    path.write_bytes(data)
    record = await storage.save_file_record(
        name=safe_name,
        path=str(path),
        size=len(data),
        kind=kind,
        mime=None,
    )
    return record
