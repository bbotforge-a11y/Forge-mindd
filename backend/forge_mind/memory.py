"""Long-term vector memory powered by ChromaDB (embedded)."""
from __future__ import annotations
import logging
import uuid
from datetime import datetime, timezone
from typing import List, Dict, Any

import chromadb
from chromadb.config import Settings

from .config import CHROMA_DIR

logger = logging.getLogger(__name__)

_client = chromadb.PersistentClient(
    path=str(CHROMA_DIR),
    settings=Settings(anonymized_telemetry=False, allow_reset=False),
)
_collection = _client.get_or_create_collection(
    name="forge_mind_memory",
    metadata={"hnsw:space": "cosine"},
)


def add_memory(text: str, kind: str = "note", source: str = "chat", extra: Dict[str, Any] | None = None) -> str:
    mem_id = str(uuid.uuid4())
    metadata = {
        "kind": kind,
        "source": source,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    if extra:
        for k, v in extra.items():
            if v is None:
                continue
            metadata[k] = v if isinstance(v, (str, int, float, bool)) else str(v)
    _collection.add(ids=[mem_id], documents=[text], metadatas=[metadata])
    return mem_id


def list_memories(limit: int = 200) -> List[Dict[str, Any]]:
    data = _collection.get(limit=limit)
    items = []
    ids = data.get("ids") or []
    docs = data.get("documents") or []
    metas = data.get("metadatas") or []
    for i, _id in enumerate(ids):
        items.append({
            "id": _id,
            "text": docs[i] if i < len(docs) else "",
            "metadata": metas[i] if i < len(metas) else {},
        })
    items.sort(key=lambda x: x["metadata"].get("created_at", ""), reverse=True)
    return items


def delete_memory(mem_id: str) -> bool:
    try:
        _collection.delete(ids=[mem_id])
        return True
    except Exception:
        logger.exception("Failed to delete memory")
        return False


def search_memories(query: str, top_k: int = 4) -> List[Dict[str, Any]]:
    if not query.strip():
        return []
    try:
        res = _collection.query(query_texts=[query], n_results=top_k)
        ids = (res.get("ids") or [[]])[0]
        docs = (res.get("documents") or [[]])[0]
        metas = (res.get("metadatas") or [[]])[0]
        dists = (res.get("distances") or [[]])[0]
        out = []
        for i, _id in enumerate(ids):
            out.append({
                "id": _id,
                "text": docs[i] if i < len(docs) else "",
                "metadata": metas[i] if i < len(metas) else {},
                "distance": dists[i] if i < len(dists) else None,
            })
        return out
    except Exception:
        logger.exception("Memory search failed")
        return []


def count_memories() -> int:
    try:
        return _collection.count()
    except Exception:
        return 0
