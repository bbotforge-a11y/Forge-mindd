"""Speech-to-text using OpenAI Whisper via emergentintegrations.

Telegram voice messages arrive as OGG Opus. Whisper accepts mp3/mp4/mpeg/mpga/m4a/wav/webm,
so we convert via ffmpeg before sending.

Order of preference for credentials:
1. OPENAI_API_KEY (user-supplied direct key) — hits OpenAI directly, bypassing Emergent proxy.
2. EMERGENT_LLM_KEY — routes through Emergent integration proxy.
"""
from __future__ import annotations
import logging
import os
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path

from emergentintegrations.llm.openai import OpenAISpeechToText

from .config import EMERGENT_LLM_KEY

logger = logging.getLogger(__name__)


def _has_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None


def _convert_to_mp3(src: Path) -> Path:
    if not _has_ffmpeg():
        raise RuntimeError("ffmpeg não está instalado — não consigo converter áudio.")
    dst = src.with_suffix(".mp3")
    cmd = ["ffmpeg", "-y", "-i", str(src), "-vn", "-ar", "16000", "-ac", "1", "-b:a", "64k", str(dst)]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg falhou: {proc.stderr.decode(errors='ignore')[-300:]}")
    return dst


_NATIVE_EXTS = {".mp3", ".mp4", ".mpeg", ".mpga", ".m4a", ".wav", ".webm"}


def _friendly_error(err: Exception) -> str:
    msg = str(err)
    if "AuthenticationError" in msg or "Incorrect API key" in msg:
        return (
            "o proxy Emergent está recusando a autenticação para o Whisper no momento. "
            "Para destravar a transcrição, adicione `OPENAI_API_KEY=sk-...` (sua chave da OpenAI) em "
            "`/app/backend/.env` e reinicie o backend. O resto do app segue usando a Emergent LLM Key normalmente."
        )
    return msg


async def transcribe_bytes(audio_bytes: bytes, source_ext: str = ".ogg", language: str = "pt") -> str:
    if not audio_bytes:
        return ""

    # Pick credential
    direct_key = os.environ.get("OPENAI_API_KEY", "").strip()
    api_key = direct_key or EMERGENT_LLM_KEY
    if not api_key:
        raise RuntimeError("Nenhuma chave configurada (defina OPENAI_API_KEY ou EMERGENT_LLM_KEY).")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        src = tmp_path / f"in-{uuid.uuid4().hex[:8]}{source_ext}"
        src.write_bytes(audio_bytes)

        target = src if src.suffix.lower() in _NATIVE_EXTS else _convert_to_mp3(src)

        stt = OpenAISpeechToText(api_key=api_key)
        try:
            with target.open("rb") as f:
                response = await stt.transcribe(
                    file=f,
                    model="whisper-1",
                    response_format="json",
                    language=language,
                    temperature=0.0,
                )
            text = getattr(response, "text", None) or ""
            return text.strip()
        except Exception as e:
            logger.exception("Whisper transcription failed")
            raise RuntimeError(_friendly_error(e)) from e
