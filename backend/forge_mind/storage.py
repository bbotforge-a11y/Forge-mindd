"""MongoDB-backed storage for conversations, files, approvals, settings."""
from __future__ import annotations
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
from pathlib import Path

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

logger = logging.getLogger(__name__)

_client = AsyncIOMotorClient(os.environ["MONGO_URL"])
_db = _client[os.environ["DB_NAME"]]

messages = _db["forge_messages"]
files_col = _db["forge_files"]
approvals = _db["forge_approvals"]
settings_col = _db["forge_settings"]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------- Messages / conversation history ----------

async def save_message(
    role: str,
    text: str,
    channel: str = "web",  # web | telegram
    attachments: Optional[List[Dict[str, Any]]] = None,
    audio_url: Optional[str] = None,
    meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    doc = {
        "id": str(uuid.uuid4()),
        "role": role,
        "text": text,
        "channel": channel,
        "attachments": attachments or [],
        "audio_url": audio_url,
        "meta": meta or {},
        "created_at": _now_iso(),
    }
    await messages.insert_one(dict(doc))
    doc.pop("_id", None)
    return doc


async def list_messages(limit: int = 200) -> List[Dict[str, Any]]:
    cursor = messages.find({}, {"_id": 0}).sort("created_at", -1).limit(limit)
    items = await cursor.to_list(length=limit)
    items.reverse()
    return items


async def recent_turns(limit: int = 10) -> List[Dict[str, Any]]:
    cursor = messages.find({}, {"_id": 0}).sort("created_at", -1).limit(limit)
    items = await cursor.to_list(length=limit)
    items.reverse()
    return items


# ---------- Files vault ----------

async def save_file_record(
    name: str,
    path: str,
    size: int,
    kind: str,            # upload | generated
    mime: Optional[str] = None,
    meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    doc = {
        "id": str(uuid.uuid4()),
        "name": name,
        "path": path,
        "size": size,
        "kind": kind,
        "mime": mime,
        "meta": meta or {},
        "created_at": _now_iso(),
    }
    await files_col.insert_one(dict(doc))
    doc.pop("_id", None)
    return doc


async def list_files() -> List[Dict[str, Any]]:
    cursor = files_col.find({}, {"_id": 0}).sort("created_at", -1).limit(500)
    return await cursor.to_list(length=500)


async def get_file(file_id: str) -> Optional[Dict[str, Any]]:
    return await files_col.find_one({"id": file_id}, {"_id": 0})


# ---------- Gatekeeper approvals ----------

async def create_approval(action: str, payload: Dict[str, Any], requested_by: str = "telegram") -> Dict[str, Any]:
    doc = {
        "id": str(uuid.uuid4()),
        "action": action,
        "payload": payload,
        "status": "pending",
        "requested_by": requested_by,
        "created_at": _now_iso(),
        "decided_at": None,
        "decision": None,
    }
    await approvals.insert_one(dict(doc))
    doc.pop("_id", None)
    return doc


async def list_approvals(status: Optional[str] = None) -> List[Dict[str, Any]]:
    q: Dict[str, Any] = {}
    if status:
        q["status"] = status
    cursor = approvals.find(q, {"_id": 0}).sort("created_at", -1).limit(200)
    return await cursor.to_list(length=200)


async def decide_approval(approval_id: str, decision: str) -> Optional[Dict[str, Any]]:
    if decision not in ("approved", "rejected"):
        return None
    await approvals.update_one(
        {"id": approval_id},
        {"$set": {"status": decision, "decision": decision, "decided_at": _now_iso()}},
    )
    return await approvals.find_one({"id": approval_id}, {"_id": 0})


# ---------- Settings ----------

DEFAULT_SETTINGS: Dict[str, Any] = {
    "voice_enabled": True,
    "voice_name": "pt-BR-AntonioNeural",
    "autonomy_level": "gatekeeper",  # gatekeeper | auto | manual
    "default_model": "gemini-2.5-flash",
}


async def get_settings() -> Dict[str, Any]:
    doc = await settings_col.find_one({"id": "main"}, {"_id": 0})
    if not doc:
        doc = {"id": "main", **DEFAULT_SETTINGS, "updated_at": _now_iso()}
        await settings_col.insert_one(dict(doc))
        doc.pop("_id", None)
    return doc


async def update_settings(patch: Dict[str, Any]) -> Dict[str, Any]:
    allowed = {"voice_enabled", "voice_name", "autonomy_level", "default_model"}
    clean = {k: v for k, v in patch.items() if k in allowed}
    clean["updated_at"] = _now_iso()
    await settings_col.update_one({"id": "main"}, {"$set": clean}, upsert=True)
    return await get_settings()
