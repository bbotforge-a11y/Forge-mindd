# Forge Mind — PRD

## Original problem statement
Evolve the private Telegram bot `@MeuForgeMindBot` (owner: Joaovitor, chat_id `5719850381`) so the owner interacts in natural language (no fixed commands) and the bot can:

1. Analyze images sent via Telegram (multimodal vision).
2. Read files (PDF, DOCX, TXT, source code, ZIP).
3. Reply with synthesized voice (Edge TTS).
4. Generate Discord bot code (Python discord.py).
5. Generate websites/apps (HTML/CSS/JS, React).
6. Accept file uploads without commands (Telegram + web).
7. Long-term memory ("Aprenda que…" → ChromaDB).
8. Private web interface at `/forge-mind`, admin-only, verifying the Telegram Chat ID.

## Architecture

- **Backend**: FastAPI (`/app/backend/server.py`) + modular package `forge_mind/`:
  - `ai.py` — Gemini 2.5 Flash via `emergentintegrations` (Emergent LLM Key)
  - `memory.py` — ChromaDB persistent client (`/app/backend/forge_data/chroma`)
  - `tts.py` — Edge TTS (pt-BR Antonio/Francisca)
  - `files.py` — PDF / DOCX / TXT / ZIP extraction (pypdf, python-docx)
  - `generator.py` — Discord bot + site generators with ```file:name``` parser
  - `intent.py` — natural-language intent router (learn / voice / discord / site / code / chat)
  - `orchestrator.py` — central dispatcher used by both Telegram and Web
  - `telegram_bot.py` — python-telegram-bot polling mode (started in FastAPI lifespan)
  - `storage.py` — MongoDB (messages, files vault, gatekeeper approvals, settings)
- **Frontend**: React (CRA+craco) at `/forge-mind/*`, "Industrial Forge" theme (zinc + ember orange, Cabinet Grotesk + IBM Plex Sans + JetBrains Mono).
- **Auth**: single-admin via Telegram Chat ID (`X-Forge-Chat-Id` header / `chat_id` body field); all `/api/forge-mind/*` endpoints guarded.

## API endpoints (all under `/api/forge-mind`)

| Method | Path | Purpose |
|--|--|--|
| POST | `/auth` | verify chat_id → admin |
| POST | `/message` | text + images_base64[] + file_ids[] + want_voice |
| POST | `/upload` | multipart large file upload |
| GET | `/history` | chronological messages |
| GET | `/files` | files vault list |
| GET | `/files/{id}/download` | stream file |
| GET | `/memory`  POST/DELETE | long-term vector memory CRUD |
| GET | `/approvals` POST `/approvals/{id}/decide` | gatekeeper queue |
| GET/PATCH | `/settings` | voice_enabled, voice_name, autonomy, default_model |
| POST | `/tts` | synthesize MP3 |
| GET | `/audio/{id}` | serve generated audio |
| GET | `/preview/{slug}/…` | serve generated site previews |
| GET | `/stats` | counters |

## User personas
- **Joaovitor (admin, only user)** — chat_id `5719850381`. Uses both Telegram and web. Technical, expects natural language.

## What's been implemented — 2026-04-20
- Telegram bot (polling): text, photo (vision), document (extraction), voice message (Whisper STT with OGG→MP3 via ffmpeg), approval inline keyboard (✅ Aprovar / ❌ Rejeitar).
- `/message` orchestrator with intent routing covering indicative + subjunctive PT-BR verbs (`crie/gere/escreva/monte/produza`).
- Discord bot + static site code generators (ZIP packaging + preview endpoint).
- **Gatekeeper wiring**: `autonomy_level=gatekeeper|manual` creates an approval row and defers the generator. Approving (web `POST /approvals/{id}/decide?decision=approved` or Telegram inline button) runs `execute_approval()` which produces the ZIP and attaches it to the original channel (web chat log or Telegram message).
- **Whisper STT** (`POST /api/forge-mind/transcribe` + Telegram voice handler): prefers user-supplied `OPENAI_API_KEY`, falls back to `EMERGENT_LLM_KEY`. Friendly PT-BR error when proxy auth fails.
- Long-term vector memory via ChromaDB; auto-save on `Aprenda que…` / `Lembre-se disso…`.
- Edge TTS with voice selection; automatic reply when intent=voice or "fale isso"-like phrases.
- React cockpit at `/forge-mind` (login → chat, files vault, memory panel, gatekeeper approvals, settings) with forge-themed dark UI.
- Full MongoDB persistence (messages/files/approvals/settings).
- Backend tests (pytest) verifying all endpoints against live preview URL — 22 passed, 2 spec-accepted skips, 1 intent regression xfail that is now FIXED.
- Token rotation: current token stored in `/app/backend/.env` as `TELEGRAM_BOT_TOKEN`.

## Prioritized backlog
- **P1**: Emergent Whisper proxy authentication — currently upstream returns `sk-proj` auth error. Needs either Emergent infra fix or user-supplied `OPENAI_API_KEY`.
- **P2**: Webhook mode (optional) — polling is fine for now.
- **P2**: Auto-deploy generated sites/bots (Vercel/Netlify API) once Joaovitor shares API keys.
- **P2**: Semantic search in memory panel (UI).
- **P3**: Multi-turn in-browser voice recording → transcription.
- **P3**: Conversation branching / named sessions.

## Setup / run
- `supervisorctl` manages backend (`:8001`) + frontend (`:3000`). Don't touch ports.
- `/app/backend/.env` holds `EMERGENT_LLM_KEY`, `TELEGRAM_BOT_TOKEN`, `ADMIN_CHAT_ID=5719850381`, `FORGE_DATA_DIR`.
- On first start, FastAPI lifespan launches Telegram polling.

## Next tasks
1. Ask Joaovitor to rotate the exposed Telegram token and update `/app/backend/.env` + restart backend.
2. Optional: implement voice-message transcription (Whisper).
3. Optional: wire Gatekeeper approvals to actually pause generator execution when autonomy=manual.
