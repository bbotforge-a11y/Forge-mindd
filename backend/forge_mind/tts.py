"""Text-to-speech using Edge TTS (free, Microsoft)."""
from __future__ import annotations
import asyncio
import logging
import uuid
from pathlib import Path

import edge_tts

from .config import AUDIO_DIR

logger = logging.getLogger(__name__)

DEFAULT_VOICE = "pt-BR-AntonioNeural"  # Brazilian Portuguese male
ALTERNATE_VOICE = "pt-BR-FranciscaNeural"


async def synthesize(text: str, voice: str = DEFAULT_VOICE) -> Path:
    """Generate an MP3 file from text, return the path."""
    if not text.strip():
        raise ValueError("Empty text for TTS")
    # Truncate very long text to avoid huge audio files
    safe_text = text.strip()[:4000]
    file_id = str(uuid.uuid4())
    out_path = AUDIO_DIR / f"{file_id}.mp3"
    communicate = edge_tts.Communicate(safe_text, voice)
    await communicate.save(str(out_path))
    return out_path


def synthesize_sync(text: str, voice: str = DEFAULT_VOICE) -> Path:
    return asyncio.run(synthesize(text, voice=voice))
