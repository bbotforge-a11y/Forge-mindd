"""LLM chat wrapper using emergentintegrations (Gemini 2.5 Flash)."""
from __future__ import annotations
import base64
import logging
from typing import List, Optional
from emergentintegrations.llm.chat import LlmChat, UserMessage, ImageContent, FileContentWithMimeType

from .config import EMERGENT_LLM_KEY, LLM_MODEL, LLM_PROVIDER, SYSTEM_PROMPT

logger = logging.getLogger(__name__)


async def chat_send(
    session_id: str,
    text: str,
    image_bytes_list: Optional[List[bytes]] = None,
    file_paths: Optional[List[tuple[str, str]]] = None,  # (path, mime)
    system_override: Optional[str] = None,
    model: Optional[str] = None,
    provider: Optional[str] = None,
) -> str:
    """Send a message to the LLM with optional images/files and return text response."""
    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=session_id,
        system_message=system_override or SYSTEM_PROMPT,
    ).with_model(provider or LLM_PROVIDER, model or LLM_MODEL)

    file_contents: list = []
    if image_bytes_list:
        for img in image_bytes_list:
            b64 = base64.b64encode(img).decode("utf-8")
            file_contents.append(ImageContent(image_base64=b64))
    if file_paths:
        for path, mime in file_paths:
            file_contents.append(FileContentWithMimeType(file_path=path, mime_type=mime))

    msg = UserMessage(
        text=text,
        file_contents=file_contents if file_contents else None,
    )

    try:
        reply = await chat.send_message(msg)
        return reply if isinstance(reply, str) else str(reply)
    except Exception as e:
        logger.exception("LLM call failed")
        return f"[Erro na LLM: {e}]"
