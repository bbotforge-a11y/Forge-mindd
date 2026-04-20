"""Code generators for Discord bots and websites, producing ZIP archives."""
from __future__ import annotations
import io
import logging
import re
import uuid
import zipfile
from pathlib import Path
from typing import List, Tuple

from .ai import chat_send
from .config import GENERATED_DIR

logger = logging.getLogger(__name__)


_DISCORD_SYSTEM = """Você é um engenheiro sênior que gera bots de Discord em Python usando discord.py 2.x.

Responda APENAS com blocos de código (não escreva explicações fora dos blocos). Use este formato EXATO:

```file:bot.py
<código python completo>
```

```file:requirements.txt
discord.py>=2.3.0
python-dotenv>=1.0.0
```

```file:.env.example
DISCORD_TOKEN=seu_token_aqui
```

```file:README.md
# Nome do Bot
Instruções curtas de como rodar.
```

Regras:
- Use discord.py (não pycord). Use commands.Bot ou app_commands conforme apropriado.
- Use intents corretos (ex.: Intents.default() + message_content=True quando precisar).
- Leia o token via os.environ.get('DISCORD_TOKEN') com load_dotenv().
- Implemente TODOS os comandos/funcionalidades pedidos.
- Código completo, pronto para rodar com `pip install -r requirements.txt && python bot.py`.
- Sem placeholders do tipo "seu código aqui"."""


_SITE_SYSTEM = """Você é um engenheiro front-end sênior. Gere um site/landing page estático completo em HTML/CSS/JS puro (sem frameworks), pronto para abrir no navegador.

Responda APENAS com blocos de código neste formato EXATO:

```file:index.html
<!DOCTYPE html>
<html>...
```

```file:styles.css
/* css */
```

```file:script.js
// js (opcional)
```

Regras:
- HTML5 válido, CSS moderno, responsivo (mobile-first).
- Design bonito, com cores e tipografia coesas.
- Sem dependências externas pesadas; pode usar fontes do Google Fonts via <link>.
- Implemente TUDO que o usuário pediu (formulários, seções, animações)."""


_FILE_BLOCK_RE = re.compile(r"```file:([^\n`]+)\n(.*?)```", re.DOTALL)


def parse_file_blocks(text: str) -> List[Tuple[str, str]]:
    files: List[Tuple[str, str]] = []
    for m in _FILE_BLOCK_RE.finditer(text or ""):
        name = m.group(1).strip()
        content = m.group(2)
        # Remove trailing newline that our fence adds
        if content.endswith("\n"):
            content = content[:-1]
        files.append((name, content))
    return files


def _write_zip(files: List[Tuple[str, str]], slug: str) -> Path:
    zip_id = f"{slug}-{uuid.uuid4().hex[:8]}"
    zip_path = GENERATED_DIR / f"{zip_id}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in files:
            safe = name.lstrip("/").replace("..", "_")
            zf.writestr(safe, content)
    return zip_path


async def generate_discord_bot(description: str, session_id: str) -> dict:
    prompt = f"Crie um bot de Discord com esta especificação:\n\n{description}\n\nRetorne no formato de blocos `file:` conforme as regras."
    reply = await chat_send(
        session_id=f"gen-discord-{session_id}",
        text=prompt,
        system_override=_DISCORD_SYSTEM,
    )
    files = parse_file_blocks(reply)
    if not files:
        return {"ok": False, "raw": reply, "error": "Não foi possível extrair blocos de arquivo."}
    zip_path = _write_zip(files, slug="discord-bot")
    return {
        "ok": True,
        "kind": "discord_bot",
        "zip_path": str(zip_path),
        "zip_name": zip_path.name,
        "files": [{"name": n, "size": len(c)} for n, c in files],
        "raw": reply,
    }


async def generate_site(description: str, session_id: str) -> dict:
    prompt = f"Crie um site estático com esta especificação:\n\n{description}\n\nRetorne no formato de blocos `file:`."
    reply = await chat_send(
        session_id=f"gen-site-{session_id}",
        text=prompt,
        system_override=_SITE_SYSTEM,
    )
    files = parse_file_blocks(reply)
    if not files:
        return {"ok": False, "raw": reply, "error": "Não foi possível extrair blocos de arquivo."}
    zip_path = _write_zip(files, slug="site")
    # Also write an html preview if index.html exists
    preview_url = None
    for name, _ in files:
        if name.endswith("index.html"):
            preview_dir = GENERATED_DIR / zip_path.stem
            preview_dir.mkdir(exist_ok=True)
            for n, c in files:
                (preview_dir / Path(n).name).write_text(c, encoding="utf-8")
            preview_url = f"/api/forge-mind/preview/{zip_path.stem}/index.html"
            break
    return {
        "ok": True,
        "kind": "site",
        "zip_path": str(zip_path),
        "zip_name": zip_path.name,
        "preview_url": preview_url,
        "files": [{"name": n, "size": len(c)} for n, c in files],
        "raw": reply,
    }
