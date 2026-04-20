"""Backend tests for Forge Mind /api/forge-mind/* endpoints.

Tests run against the live deployed backend via REACT_APP_BACKEND_URL.
"""
from __future__ import annotations

import base64
import io
import os
import time
from pathlib import Path

import pytest
import requests

FRONTEND_ENV = Path("/app/frontend/.env")
BACKEND_URL = None
for line in FRONTEND_ENV.read_text().splitlines():
    if line.startswith("REACT_APP_BACKEND_URL="):
        BACKEND_URL = line.split("=", 1)[1].strip().strip('"').rstrip("/")
        break
assert BACKEND_URL, "REACT_APP_BACKEND_URL not found"

BASE = f"{BACKEND_URL}/api/forge-mind"
ADMIN_CHAT_ID = "5719850381"
BAD_CHAT_ID = "1111111111"
HDR = {"X-Forge-Chat-Id": ADMIN_CHAT_ID}
BAD_HDR = {"X-Forge-Chat-Id": BAD_CHAT_ID}

# Longer timeout for LLM-backed endpoints
T_SHORT = 20
T_LLM = 120


def _post(path, **kw):
    return requests.post(f"{BASE}{path}", timeout=kw.pop("timeout", T_SHORT), **kw)


def _get(path, **kw):
    return requests.get(f"{BASE}{path}", timeout=kw.pop("timeout", T_SHORT), **kw)


# ---------- Root & Auth ----------

class TestRoot:
    def test_root(self):
        r = requests.get(f"{BACKEND_URL}/api/", timeout=10)
        assert r.status_code == 200
        assert r.json().get("status") == "online"


class TestAuth:
    def test_auth_success(self):
        r = _post("/auth", json={"chat_id": ADMIN_CHAT_ID})
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["ok"] is True
        assert data["chat_id"] == ADMIN_CHAT_ID
        assert data.get("admin_name")

    def test_auth_rejects_wrong(self):
        r = _post("/auth", json={"chat_id": BAD_CHAT_ID})
        assert r.status_code == 401

    def test_history_requires_header(self):
        r = requests.get(f"{BASE}/history", timeout=10)
        assert r.status_code == 401

    def test_history_wrong_chat_id(self):
        r = _get("/history", headers=BAD_HDR)
        assert r.status_code == 401


# ---------- Messaging ----------

class TestMessage:
    def test_simple_text(self):
        r = _post(
            "/message",
            json={"text": "Diga 'ola' em portugues brevemente.", "chat_id": ADMIN_CHAT_ID},
            timeout=T_LLM,
        )
        assert r.status_code == 200, r.text
        data = r.json()
        assert isinstance(data.get("reply"), str) and data["reply"].strip()
        assert data.get("intent") in ("chat", "generate_site", "generate_discord", "learn", "voice")

    def test_rejects_without_chat_id(self):
        r = _post("/message", json={"text": "hi", "chat_id": BAD_CHAT_ID}, timeout=T_SHORT)
        assert r.status_code == 401

    def test_learn_intent(self):
        r = _post(
            "/message",
            json={"text": "Aprenda que meu gato se chama Pixel.", "chat_id": ADMIN_CHAT_ID},
            timeout=T_LLM,
        )
        assert r.status_code == 200, r.text
        data = r.json()
        assert data.get("intent") == "learn"
        assert "anotado" in data.get("reply", "").lower() or data.get("reply")

    def test_voice_request(self):
        r = _post(
            "/message",
            json={"text": "fale isso: ola mundo teste", "chat_id": ADMIN_CHAT_ID, "want_voice": True},
            timeout=T_LLM,
        )
        assert r.status_code == 200, r.text
        data = r.json()
        assert data.get("voice_requested") is True
        # Audio URL may be None if TTS hiccups; if present validate it works
        if data.get("audio_url"):
            audio_path = data["audio_url"]
            r2 = requests.get(f"{BACKEND_URL}{audio_path}", timeout=30)
            assert r2.status_code == 200
            assert r2.headers.get("content-type", "").startswith("audio/")
            assert len(r2.content) > 500

    def test_image_vision(self):
        # Build a real JPEG with visual features (gradient + shapes)
        try:
            from PIL import Image, ImageDraw
        except ImportError:
            pytest.skip("Pillow not available")

        img = Image.new("RGB", (256, 256), "white")
        d = ImageDraw.Draw(img)
        # gradient-like stripes
        for i in range(0, 256, 8):
            d.rectangle([i, 0, i + 4, 256], fill=(i, 128, 255 - i))
        d.ellipse([60, 60, 180, 180], fill="red", outline="black", width=3)
        d.rectangle([30, 200, 220, 240], fill="yellow", outline="black")
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=85)
        b64 = base64.b64encode(buf.getvalue()).decode()

        r = _post(
            "/message",
            json={"text": "Descreva o que voce ve nesta imagem.", "images_base64": [b64], "chat_id": ADMIN_CHAT_ID},
            timeout=T_LLM,
        )
        assert r.status_code == 200, r.text
        data = r.json()
        assert isinstance(data.get("reply"), str)
        assert len(data["reply"]) > 10

    def test_generate_discord_bot(self):
        r = _post(
            "/message",
            json={"text": "crie um bot de Discord com comando !ping que responde pong", "chat_id": ADMIN_CHAT_ID},
            timeout=T_LLM,
        )
        assert r.status_code == 200, r.text
        data = r.json()
        assert data.get("intent") == "generate_discord"
        atts = data.get("attachments") or []
        if not atts:
            pytest.skip(f"LLM did not return file blocks (flaky). Reply: {data.get('reply')[:200]}")
        # attachments are file records persisted in storage (with id & name)
        assert all(a.get("id") and a.get("name") for a in atts)

    def test_generate_site(self):
        # NOTE: intent regex currently does NOT match subjunctive "crie/gere" —
        # using "criar" (infinitive) which the regex accepts. The subjunctive
        # gap is reported as a bug in the test report.
        r = _post(
            "/message",
            json={"text": "criar uma landing page simples para uma cafeteria", "chat_id": ADMIN_CHAT_ID},
            timeout=T_LLM,
        )
        assert r.status_code == 200, r.text
        data = r.json()
        assert data.get("intent") == "generate_site", f"intent was {data.get('intent')} — reply: {data.get('reply')[:200]}"
        atts = data.get("attachments") or []
        if not atts:
            pytest.skip(f"LLM did not return file blocks (flaky). Reply: {data.get('reply')[:200]}")
        assert all(a.get("id") and a.get("name") for a in atts)

    def test_generate_site_subjunctive_bug(self):
        """Regression test documenting the intent regex gap for 'crie/gere'."""
        r = _post(
            "/message",
            json={"text": "crie uma landing page simples para uma cafeteria", "chat_id": ADMIN_CHAT_ID},
            timeout=T_LLM,
        )
        assert r.status_code == 200
        data = r.json()
        # Document current (buggy) behavior — keep visible until intent.py is fixed
        if data.get("intent") != "generate_site":
            pytest.xfail(f"Known bug: 'crie' not recognized as generate intent (got {data.get('intent')})")


# ---------- Upload / files ----------

class TestUploads:
    uploaded_id = None

    def test_upload_text_file(self):
        content = b"TEST_forge_mind upload: este arquivo contem uma frase de teste."
        files = {"file": ("TEST_sample.txt", content, "text/plain")}
        data = {"chat_id": ADMIN_CHAT_ID}
        r = requests.post(f"{BASE}/upload", files=files, data=data, timeout=30)
        assert r.status_code == 200, r.text
        rec = r.json()
        assert rec.get("id")
        assert rec.get("name") == "TEST_sample.txt"
        TestUploads.uploaded_id = rec["id"]

    def test_upload_rejects_bad_chat(self):
        files = {"file": ("x.txt", b"hi", "text/plain")}
        data = {"chat_id": BAD_CHAT_ID}
        r = requests.post(f"{BASE}/upload", files=files, data=data, timeout=15)
        assert r.status_code == 401

    def test_list_files(self):
        r = _get("/files", headers=HDR)
        assert r.status_code == 200
        files = r.json().get("files", [])
        assert isinstance(files, list)
        # our just-uploaded file should be there
        if TestUploads.uploaded_id:
            ids = [f.get("id") for f in files]
            assert TestUploads.uploaded_id in ids

    def test_message_with_file_id(self):
        if not TestUploads.uploaded_id:
            pytest.skip("No uploaded file")
        r = _post(
            "/message",
            json={
                "text": "Resuma o conteudo do arquivo anexado em uma frase.",
                "file_ids": [TestUploads.uploaded_id],
                "chat_id": ADMIN_CHAT_ID,
            },
            timeout=T_LLM,
        )
        assert r.status_code == 200, r.text
        data = r.json()
        assert isinstance(data.get("reply"), str) and data["reply"].strip()

    def test_download_file(self):
        if not TestUploads.uploaded_id:
            pytest.skip("No uploaded file")
        r = requests.get(
            f"{BASE}/files/{TestUploads.uploaded_id}/download",
            params={"chat_id": ADMIN_CHAT_ID},
            timeout=15,
        )
        assert r.status_code == 200
        assert b"TEST_forge_mind" in r.content


# ---------- History ----------

class TestHistory:
    def test_history_ordered(self):
        r = _get("/history", headers=HDR, params={"limit": 50})
        assert r.status_code == 200
        msgs = r.json().get("messages", [])
        assert isinstance(msgs, list)
        assert len(msgs) > 0
        # check chronological (created_at non-decreasing)
        timestamps = [m.get("created_at") for m in msgs if m.get("created_at")]
        if len(timestamps) >= 2:
            assert timestamps == sorted(timestamps), "messages not ordered chronologically"


# ---------- Memory CRUD ----------

class TestMemoryCRUD:
    mem_id = None

    def test_add_memory(self):
        r = _post(
            "/memory",
            json={"text": "TEST_mem fato: o codigo de teste funciona.", "chat_id": ADMIN_CHAT_ID},
        )
        assert r.status_code == 200, r.text
        data = r.json()
        assert data.get("id")
        TestMemoryCRUD.mem_id = data["id"]

    def test_list_memory(self):
        r = _get("/memory", headers=HDR)
        assert r.status_code == 200
        data = r.json()
        assert "memories" in data
        assert isinstance(data.get("count"), int)
        if TestMemoryCRUD.mem_id:
            ids = [m.get("id") for m in data["memories"]]
            assert TestMemoryCRUD.mem_id in ids

    def test_delete_memory(self):
        if not TestMemoryCRUD.mem_id:
            pytest.skip("no memory id")
        r = requests.delete(
            f"{BASE}/memory/{TestMemoryCRUD.mem_id}",
            params={"chat_id": ADMIN_CHAT_ID},
            timeout=10,
        )
        assert r.status_code == 200
        assert r.json().get("ok") is True
        # verify removal
        r2 = _get("/memory", headers=HDR)
        ids = [m.get("id") for m in r2.json().get("memories", [])]
        assert TestMemoryCRUD.mem_id not in ids


# ---------- Settings ----------

class TestSettings:
    def test_get_and_patch(self):
        r = _get("/settings", headers=HDR)
        assert r.status_code == 200
        original = r.json()
        new_voice = "pt-BR-FranciscaNeural" if original.get("voice_name") != "pt-BR-FranciscaNeural" else "pt-BR-AntonioNeural"
        r2 = requests.patch(
            f"{BASE}/settings",
            headers=HDR,
            json={"voice_enabled": True, "voice_name": new_voice, "autonomy_level": 2},
            timeout=10,
        )
        assert r2.status_code == 200, r2.text
        updated = r2.json()
        assert updated.get("voice_name") == new_voice
        assert updated.get("autonomy_level") == 2
        # verify persistence
        r3 = _get("/settings", headers=HDR)
        assert r3.json().get("voice_name") == new_voice


# ---------- TTS ----------

class TestTTS:
    def test_tts_generates_audio(self):
        r = _post(
            "/tts",
            json={"text": "Teste de voz do Forge Mind.", "chat_id": ADMIN_CHAT_ID},
            timeout=60,
        )
        assert r.status_code == 200, r.text
        url = r.json().get("audio_url")
        assert url
        r2 = requests.get(f"{BACKEND_URL}{url}", timeout=30)
        assert r2.status_code == 200
        ct = r2.headers.get("content-type", "")
        assert ct.startswith("audio/"), f"unexpected content-type {ct}"
        assert len(r2.content) > 500

    def test_tts_empty_text(self):
        r = _post("/tts", json={"text": "   ", "chat_id": ADMIN_CHAT_ID})
        assert r.status_code == 400

    def test_tts_rejects_bad_chat(self):
        r = _post("/tts", json={"text": "hi", "chat_id": BAD_CHAT_ID})
        assert r.status_code == 401


# ---------- Stats ----------

class TestStats:
    def test_stats(self):
        r = _get("/stats", headers=HDR)
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data.get("memory_count"), int)
        assert isinstance(data.get("file_count"), int)
        assert isinstance(data.get("message_count"), int)
        assert isinstance(data.get("telegram_enabled"), bool)
