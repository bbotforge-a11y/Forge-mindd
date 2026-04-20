"""Telegram bot runner — polling mode. Accepts text, images, files, voice messages (Whisper STT).
Also presents inline buttons for Gatekeeper approvals."""
from __future__ import annotations
import asyncio
import logging
from pathlib import Path
from typing import Optional

from telegram import Update, InputFile, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ChatAction
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

from . import orchestrator, storage, memory, tts, stt
from .config import TELEGRAM_BOT_TOKEN, ADMIN_CHAT_ID, ADMIN_NAME

logger = logging.getLogger(__name__)


def _is_admin(update: Update) -> bool:
    if not ADMIN_CHAT_ID:
        return True
    chat_id = str(update.effective_chat.id if update.effective_chat else "")
    return chat_id == str(ADMIN_CHAT_ID)


async def _deny(update: Update):
    if update.message:
        await update.message.reply_text("🔒 Acesso negado. Este bot é privado.")


def _approval_keyboard(approval_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[
            InlineKeyboardButton("✅ Aprovar", callback_data=f"approve:{approval_id}"),
            InlineKeyboardButton("❌ Rejeitar", callback_data=f"reject:{approval_id}"),
        ]]
    )


async def _send_reply(update: Update, result: dict):
    reply_text = result.get("reply") or "(sem resposta)"
    voice_requested = result.get("voice_requested", False)
    settings_doc = await storage.get_settings()

    async def _send_text(text: str, reply_markup=None):
        MAX = 3800
        if len(text) <= MAX:
            await update.message.reply_text(text, parse_mode=None, reply_markup=reply_markup)
        else:
            for i in range(0, len(text), MAX):
                last = i + MAX >= len(text)
                await update.message.reply_text(text[i:i + MAX], reply_markup=reply_markup if last else None)

    # If gatekeeper pending → attach inline buttons
    if result.get("gatekeeper_pending") and result.get("approval_id"):
        await _send_text(reply_text, reply_markup=_approval_keyboard(result["approval_id"]))
    else:
        await _send_text(reply_text)

    # Send attachments
    for att in result.get("attachments", []):
        path = Path(att["path"]) if att.get("path") else None
        if path and path.exists():
            try:
                with path.open("rb") as f:
                    await update.message.reply_document(document=InputFile(f, filename=att["name"]))
            except Exception:
                logger.exception("Failed to send attachment %s", path)

    # Voice reply
    if voice_requested and settings_doc.get("voice_enabled", True):
        try:
            audio_path = await tts.synthesize(
                reply_text,
                voice=settings_doc.get("voice_name", tts.DEFAULT_VOICE),
            )
            with audio_path.open("rb") as f:
                await update.message.reply_voice(voice=InputFile(f, filename=audio_path.name))
        except Exception:
            logger.exception("Voice synth failed")


# ---- Handlers ----

async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_admin(update):
        return await _deny(update)
    await update.message.reply_text(
        f"🧠 Forge Mind ativado, {ADMIN_NAME}!\n\n"
        "Fale comigo em linguagem natural. Posso:\n"
        "• analisar imagens (envie uma foto)\n"
        "• ler PDF/DOCX/TXT/ZIP/código (envie como documento)\n"
        "• transcrever áudios (envie uma mensagem de voz)\n"
        "• responder em voz (ex.: \"fale isso: ...\")\n"
        "• criar bots de Discord / sites (com aprovação do Gatekeeper)\n"
        "• aprender com exemplos (ex.: \"Aprenda que ...\")\n\n"
        "Tudo sem comandos fixos."
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_admin(update):
        return await _deny(update)
    await update.message.reply_text(
        "Comandos opcionais (use linguagem natural sempre que preferir):\n"
        "/start — saudação\n"
        "/status — memórias e arquivos armazenados\n"
        "/help — esta ajuda"
    )


async def status_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_admin(update):
        return await _deny(update)
    mem_count = memory.count_memories()
    files = await storage.list_files()
    pending = [a for a in await storage.list_approvals(status="pending")]
    await update.message.reply_text(
        f"📊 Status Forge Mind\n"
        f"• Memórias: {mem_count}\n"
        f"• Arquivos no cofre: {len(files)}\n"
        f"• Aprovações pendentes: {len(pending)}\n"
        f"• Modelo: gemini-2.5-flash\n"
        f"• Admin: {ADMIN_NAME} ({ADMIN_CHAT_ID})"
    )


async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_admin(update):
        return await _deny(update)
    text = update.message.text or ""
    await update.message.chat.send_action(ChatAction.TYPING)
    result = await orchestrator.handle_incoming(text=text, channel="telegram")
    await _send_reply(update, result)


async def photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_admin(update):
        return await _deny(update)
    await update.message.chat.send_action(ChatAction.TYPING)
    caption = update.message.caption or "Analise esta imagem e me diga o que tem nela."
    image_bytes_list: list[bytes] = []
    if update.message.photo:
        photo = update.message.photo[-1]
        f = await photo.get_file()
        buf = await f.download_as_bytearray()
        image_bytes_list.append(bytes(buf))
    result = await orchestrator.handle_incoming(
        text=caption,
        channel="telegram",
        image_bytes_list=image_bytes_list,
    )
    await _send_reply(update, result)


async def document_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_admin(update):
        return await _deny(update)
    await update.message.chat.send_action(ChatAction.TYPING)
    doc = update.message.document
    caption = update.message.caption or f"Analise este arquivo ({doc.file_name}) e me dê um resumo/estrutura."
    file_paths: list[Path] = []
    records: list[dict] = []
    if doc:
        tg_file = await doc.get_file()
        data = await tg_file.download_as_bytearray()
        rec = await orchestrator.save_uploaded_bytes(doc.file_name or "upload.bin", bytes(data))
        records.append(rec)
        file_paths.append(Path(rec["path"]))
    result = await orchestrator.handle_incoming(
        text=caption,
        channel="telegram",
        file_paths=file_paths,
        uploaded_file_records=records,
    )
    await _send_reply(update, result)


async def voice_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Receive voice/audio messages, transcribe via Whisper, then route transcript through orchestrator."""
    if not _is_admin(update):
        return await _deny(update)
    await update.message.chat.send_action(ChatAction.TYPING)

    audio_obj = update.message.voice or update.message.audio
    if not audio_obj:
        return await update.message.reply_text("Não consegui identificar o áudio.")

    try:
        tg_file = await audio_obj.get_file()
        data = await tg_file.download_as_bytearray()
    except Exception:
        logger.exception("Telegram audio download failed")
        return await update.message.reply_text("Falha ao baixar o áudio do Telegram.")

    mime = getattr(audio_obj, "mime_type", "") or ""
    ext = ".ogg"
    if "mpeg" in mime or "mp3" in mime:
        ext = ".mp3"
    elif "wav" in mime:
        ext = ".wav"
    elif "m4a" in mime or "mp4" in mime:
        ext = ".m4a"
    elif "webm" in mime:
        ext = ".webm"

    try:
        transcript = await stt.transcribe_bytes(bytes(data), source_ext=ext, language="pt")
    except Exception as e:
        logger.exception("Whisper STT failed")
        return await update.message.reply_text(f"Não consegui transcrever o áudio: {e}")

    if not transcript:
        return await update.message.reply_text("Áudio recebido mas vazio/ininteligível.")

    # Echo the transcript back for transparency
    await update.message.reply_text(f"🎙 Transcrito: _{transcript}_", parse_mode="Markdown")

    result = await orchestrator.handle_incoming(text=transcript, channel="telegram")
    await _send_reply(update, result)


async def approval_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_admin(update):
        return
    query = update.callback_query
    await query.answer()
    data = query.data or ""
    if ":" not in data:
        return
    action, approval_id = data.split(":", 1)
    if action == "approve":
        result = await orchestrator.execute_approval(approval_id)
        await storage.decide_approval(approval_id, "approved")
        try:
            await query.edit_message_reply_markup(reply_markup=None)
            await query.edit_message_text(f"{query.message.text}\n\n✅ Aprovado — executando...")
        except Exception:
            pass
        reply_text = result.get("reply") or "Executado."
        await context.bot.send_message(chat_id=query.message.chat.id, text=reply_text[:3800])
        for att in result.get("attachments", []):
            path = Path(att["path"]) if att.get("path") else None
            if path and path.exists():
                try:
                    with path.open("rb") as f:
                        await context.bot.send_document(chat_id=query.message.chat.id, document=InputFile(f, filename=att["name"]))
                except Exception:
                    logger.exception("Failed to send attachment after approval")
    elif action == "reject":
        await storage.decide_approval(approval_id, "rejected")
        try:
            await query.edit_message_reply_markup(reply_markup=None)
            await query.edit_message_text(f"{query.message.text}\n\n❌ Rejeitado.")
        except Exception:
            pass


# ---- Bot lifecycle ----

_app: Optional[Application] = None


def is_enabled() -> bool:
    return bool(TELEGRAM_BOT_TOKEN and TELEGRAM_BOT_TOKEN.strip())


async def start_polling():
    global _app
    if not is_enabled():
        logger.warning("TELEGRAM_BOT_TOKEN not set — Telegram polling disabled.")
        return
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("status", status_cmd))
    app.add_handler(CallbackQueryHandler(approval_callback, pattern=r"^(approve|reject):"))
    app.add_handler(MessageHandler(filters.PHOTO, photo_handler))
    app.add_handler(MessageHandler(filters.Document.ALL, document_handler))
    app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO, voice_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))

    await app.initialize()
    await app.start()
    await app.updater.start_polling(drop_pending_updates=True)
    _app = app
    logger.info("Forge Mind Telegram bot polling started.")


async def stop_polling():
    global _app
    if _app is None:
        return
    try:
        await _app.updater.stop()
        await _app.stop()
        await _app.shutdown()
    except Exception:
        logger.exception("Error stopping Telegram app")
    _app = None


async def notify_admin(text: str):
    """Send an arbitrary message to the admin chat (used when approvals are triggered via web)."""
    global _app
    if _app is None or not ADMIN_CHAT_ID:
        return
    try:
        await _app.bot.send_message(chat_id=int(ADMIN_CHAT_ID), text=text[:3800])
    except Exception:
        logger.exception("notify_admin failed")
