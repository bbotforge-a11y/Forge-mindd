"""File content extraction: PDF, DOCX, TXT, code, ZIP."""
from __future__ import annotations
import io
import logging
import zipfile
from pathlib import Path
from typing import Tuple

from pypdf import PdfReader
from docx import Document

logger = logging.getLogger(__name__)

TEXT_EXTS = {
    ".txt", ".md", ".csv", ".log", ".json", ".xml", ".yaml", ".yml",
    ".py", ".js", ".jsx", ".ts", ".tsx", ".html", ".css", ".scss",
    ".java", ".c", ".cpp", ".go", ".rs", ".rb", ".php", ".sh", ".sql",
    ".env", ".ini", ".toml",
}

MAX_TEXT_CHARS = 40_000  # truncate to keep prompt size sane


def _truncate(s: str) -> str:
    if len(s) > MAX_TEXT_CHARS:
        return s[:MAX_TEXT_CHARS] + "\n\n[... conteúdo truncado ...]"
    return s


def extract_pdf(path: Path) -> str:
    try:
        reader = PdfReader(str(path))
        pages = []
        for i, page in enumerate(reader.pages):
            try:
                pages.append(page.extract_text() or "")
            except Exception:
                pages.append(f"[página {i+1}: falha na extração]")
        return _truncate("\n\n".join(pages).strip())
    except Exception as e:
        logger.exception("PDF extraction failed")
        return f"[Erro ao ler PDF: {e}]"


def extract_docx(path: Path) -> str:
    try:
        doc = Document(str(path))
        parts = [p.text for p in doc.paragraphs if p.text]
        for table in doc.tables:
            for row in table.rows:
                parts.append(" | ".join(c.text for c in row.cells))
        return _truncate("\n".join(parts).strip())
    except Exception as e:
        logger.exception("DOCX extraction failed")
        return f"[Erro ao ler DOCX: {e}]"


def extract_text_file(path: Path) -> str:
    try:
        data = path.read_bytes()
        try:
            return _truncate(data.decode("utf-8"))
        except UnicodeDecodeError:
            return _truncate(data.decode("latin-1", errors="replace"))
    except Exception as e:
        return f"[Erro ao ler texto: {e}]"


def extract_zip(path: Path) -> str:
    try:
        parts = []
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            parts.append(f"ZIP contém {len(names)} entradas:")
            for n in names[:50]:
                parts.append(f"  - {n}")
            if len(names) > 50:
                parts.append(f"  ... e mais {len(names) - 50} arquivos")
            # Try to extract text content of a few small text files
            for n in names:
                if len(parts) > 200:
                    break
                ext = Path(n).suffix.lower()
                if ext in TEXT_EXTS:
                    try:
                        with z.open(n) as f:
                            data = f.read(20_000)
                        try:
                            content = data.decode("utf-8")
                        except UnicodeDecodeError:
                            content = data.decode("latin-1", errors="replace")
                        parts.append(f"\n--- {n} ---\n{content}")
                    except Exception:
                        pass
        return _truncate("\n".join(parts))
    except Exception as e:
        logger.exception("ZIP extraction failed")
        return f"[Erro ao ler ZIP: {e}]"


def extract_any(path: Path, filename: str | None = None) -> Tuple[str, str]:
    """Return (extracted_text, kind)."""
    name = filename or path.name
    ext = Path(name).suffix.lower()
    if ext == ".pdf":
        return extract_pdf(path), "pdf"
    if ext == ".docx":
        return extract_docx(path), "docx"
    if ext == ".zip":
        return extract_zip(path), "zip"
    if ext in TEXT_EXTS:
        return extract_text_file(path), "text"
    return f"[Tipo de arquivo '{ext or 'desconhecido'}' não é extraível como texto; nome={name}]", "binary"
