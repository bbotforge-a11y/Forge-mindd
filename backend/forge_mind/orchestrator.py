"""Core orchestrator — receives a message (text + optional images/files) and decides how to respond.
Shared by both web API and Telegram bot."""
from __future__ import annotations
import logging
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

# Actions that go through Gatekeeper when autonomy != 'auto'
GATED_INTENTS = {"generate_discord", "generate_site"}
_GATED_LABEL = {
    "generate_discord": "Criar bot de Discord",
    "generate_site": "Gerar site/landing page",
}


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


async def _run_generator(kind: str, description: str) -> Dict[str, Any]:
    """Run the actual generator and persist the ZIP. Returns a dict with reply_text + attachment records."""
    generated_files: List[Dict[str, Any]] = []
    if kind == "generate_discord":
        result = await generate_discord_bot(description=description, session_id=SESSION_ID)
        generator_name = "discord_bot"
        ok_prefix = "Pronto. Gerei o bot de Discord"
    elif kind == "generate_site":
        result = await generate_site(description=description, session_id=SESSION_ID)
        generator_name = "site"
        ok_prefix = "Pronto. Gerei o site"
    else:
        return {"ok": False, "reply_text": f"Gerador desconhecido: {kind}", "attachments": []}

    if result.get("ok"):
        zip_path = Path(result["zip_path"])
        rec = await storage.save_file_record(
            name=result["zip_name"],
            path=str(zip_path),
            size=zip_path.stat().st_size,
            kind="generated",
            mime="application/zip",
            meta={"generator": generator_name, "files": result["files"], "preview_url": result.get("preview_url")},
        )
        generated_files.append(rec)
        preview = f"\n\nPrévia: {result['preview_url']}" if result.get("preview_url") else ""
        reply_text = f"{ok_prefix} com {len(result['files'])} arquivo(s). Baixe o ZIP: **{result['zip_name']}**.{preview}\n\nArquivos:\n" + "\n".join(f"- {f['name']}" for f in result["files"])
        return {"ok": True, "reply_text": reply_text, "attachments": generated_files}
    return {
        "ok": False,
        "reply_text": f"Tentei gerar, mas não consegui extrair arquivos da resposta da LLM. Cru:\n\n{result.get('raw','')[:1200]}",
        "attachments": [],
    }


async def execute_approval(approval_id: str) -> Dict[str, Any]:
    """Execute a pending approval (generator action). Returns the assistant reply payload.
    Also persists the assistant message in the channel of origin and updates the approval record."""
    approvals_list = await storage.list_approvals()
    rec = next((a for a in approvals_list if a["id"] == approval_id), None)
    if not rec:
        return {"ok": False, "reply": "Aprovação não encontrada.", "attachments": []}

    payload = rec.get("payload") or {}
    kind = payload.get("intent") or rec.get("action")
    description = payload.get("description") or ""
    channel = payload.get("channel") or "web"

    gen = await _run_generator(kind, description)
    # Update the approval row with the result
    from .storage import approvals as approvals_col
    await approvals_col.update_one(
        {"id": approval_id},
        {"$set": {"payload.result": {
            "ok": gen["ok"],
            "attachments": gen["attachments"],
            "reply": gen["reply_text"],
        }}},
    )

    await storage.save_message(
        role="assistant",
        text=gen["reply_text"],
        channel=channel,
        attachments=[{"kind": "file", "file_id": f["id"], "name": f["name"]} for f in gen["attachments"]],
        meta={"intent": kind, "approval_id": approval_id, "approved": True},
    )
    return {"ok": gen["ok"], "reply": gen["reply_text"], "attachments": gen["attachments"], "intent": kind, "channel": channel}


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
                content, kind_ = extract_any(p)
                file_context_parts.append(f"Arquivo: {p.name} (tipo: {kind_})\n---\n{content}\n---")
            except Exception as e:
                file_context_parts.append(f"Arquivo: {p.name} -> falha: {e}")

    # 2) Generation intents (Discord bot / site) — gated by settings.autonomy_level
    if intent.kind in GATED_INTENTS:
        settings_doc = await storage.get_settings()
        autonomy = settings_doc.get("autonomy_level", "gatekeeper")
        description = text + ("\n\n" + "\n\n".join(file_context_parts) if file_context_parts else "")

        if autonomy == "auto":
            # Execute immediately
            gen = await _run_generator(intent.kind, description)
            await storage.save_message(
                role="assistant",
                text=gen["reply_text"],
                channel=channel,
                attachments=[{"kind": "file", "file_id": f["id"], "name": f["name"]} for f in gen["attachments"]],
                meta={"intent": intent.kind, "approved": "auto"},
            )
            return {"reply": gen["reply_text"], "attachments": gen["attachments"], "intent": intent.kind}

        # Otherwise (gatekeeper / manual): create approval and defer
        label = _GATED_LABEL.get(intent.kind, intent.kind)
        approval = await storage.create_approval(
            action=intent.kind,
            payload={
                "intent": intent.kind,
                "description": description,
                "channel": channel,
                "label": label,
                "summary": text[:280],
            },
            requested_by=channel,
        )
        reply_text = (
            f"🛡 Gatekeeper: a ação **{label}** precisa da sua aprovação.\n\n"
            f"Resumo: _{text[:200]}_\n\n"
            f"ID da solicitação: `{approval['id']}`.\n"
            f"Aprove na aba Gatekeeper do cockpit web ou no Telegram para eu executar."
        )
        await storage.save_message(
            role="assistant",
            text=reply_text,
            channel=channel,
            meta={"intent": intent.kind, "approval_id": approval["id"], "status": "pending"},
        )
        return {
            "reply": reply_text,
            "attachments": [],
            "intent": intent.kind,
            "approval_id": approval["id"],
            "gatekeeper_pending": True,
        }

    # 3) Voice / chat / generate_code → regular LLM reply (with images/files context)
    prompt = await _build_context_prompt(text)

    user_text_for_llm = text
    if file_context_parts:
        user_text_for_llm += "\n\nConteúdo dos arquivos enviados:\n\n" + "\n\n".join(file_context_parts)

    reply_text = await chat_send(
        session_id=SESSION_ID,
        text=user_text_for_llm,
        image_bytes_list=image_bytes_list,
        system_override=prompt,
    )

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
