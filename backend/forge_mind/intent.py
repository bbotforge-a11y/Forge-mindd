"""Natural language intent router — detects what the user wants without fixed commands."""
from __future__ import annotations
import re
from dataclasses import dataclass
from typing import Literal, Optional

IntentKind = Literal[
    "learn",           # "Aprenda que ...", "Lembre-se disso ..."
    "voice",           # "Fale ...", "me diga em voz ..."
    "generate_discord",
    "generate_site",
    "generate_code",
    "chat",            # default
]


@dataclass
class Intent:
    kind: IntentKind
    cleaned_text: str
    metadata: dict


# Regex patterns (case-insensitive, accent-tolerant via str.lower + normalisation)
_LEARN_RE = re.compile(r"^\s*(aprenda\s+que|lembre-?se\s+(disso|que|disto)|memorize(\s+isto)?|guarde\s+na\s+memoria|anota(\s+ai)?)\s*[:,\-]?\s*(.*)", re.IGNORECASE | re.DOTALL)
_VOICE_RE = re.compile(r"^\s*(fale|diga(\s+em\s+voz)?|me\s+responda?\s+em\s+voz|responda\s+em\s+(voz|audio)|audio\s+por\s+favor|quero\s+(ouvir|em\s+audio)|gere\s+o\s+audio)\s*[:,\-]?\s*(.*)", re.IGNORECASE | re.DOTALL)
# Verb alternation covering indicative (cria/gera) + subjunctive/imperative (crie/gere/escreva/monte/produza/faca) forms
_VERB_CREATE = r"(?:cria(?:r)?|crie|gera(?:r)?|gere|escreva?|monta(?:r)?|monte|produza(?:r)?|produz|faca|faz|faca\s+ai|faz\s+ai|constr(?:oi|ua|uir)|desenvolva?|implemente?|elabor[ea])"
_DISCORD_RE = re.compile(r"\b(bot|robo)\s+(do|de|para|pro|pra)\s+discord\b|\bdiscord\s+bot\b", re.IGNORECASE)
_SITE_RE = re.compile(rf"\b{_VERB_CREATE}\s+(um(a)?\s+)?(site|pagina|landing|portfolio|html|webapp|aplicacao\s+web|react\s+app)\b", re.IGNORECASE)
_CODE_RE = re.compile(rf"\b{_VERB_CREATE}\s+(um(a)?\s+)?(script|codigo|função|funcao|api|endpoint|servidor|backend|frontend)\b", re.IGNORECASE)


def _normalize(s: str) -> str:
    return s.replace("á", "a").replace("à", "a").replace("ã", "a").replace("â", "a") \
            .replace("é", "e").replace("ê", "e").replace("í", "i").replace("ó", "o") \
            .replace("ô", "o").replace("õ", "o").replace("ú", "u").replace("ç", "c")


def detect_intent(text: str) -> Intent:
    if not text:
        return Intent(kind="chat", cleaned_text="", metadata={})
    raw = text.strip()
    norm = _normalize(raw)

    m = _LEARN_RE.match(norm)
    if m:
        payload = m.group(5) or ""
        # Map back to original: take substring after the match length in raw (best effort)
        idx = norm.lower().find(payload.lower()) if payload else -1
        cleaned = raw[idx:].strip() if idx >= 0 and payload else raw
        return Intent(kind="learn", cleaned_text=cleaned or raw, metadata={})

    m = _VOICE_RE.match(norm)
    if m:
        payload = m.group(5) or ""
        idx = norm.lower().find(payload.lower()) if payload else -1
        cleaned = raw[idx:].strip() if idx >= 0 and payload else raw
        return Intent(kind="voice", cleaned_text=cleaned or raw, metadata={})

    if _DISCORD_RE.search(norm):
        return Intent(kind="generate_discord", cleaned_text=raw, metadata={})

    if _SITE_RE.search(norm):
        return Intent(kind="generate_site", cleaned_text=raw, metadata={})

    if _CODE_RE.search(norm):
        return Intent(kind="generate_code", cleaned_text=raw, metadata={})

    return Intent(kind="chat", cleaned_text=raw, metadata={})


def wants_voice_reply(text: str) -> bool:
    """Heuristic: did the user explicitly ask for a voice reply?"""
    if not text:
        return False
    norm = _normalize(text.lower())
    triggers = [
        "fale isso", "fale assim", "em voz", "em audio", "por audio",
        "responda em voz", "responda em audio", "me diga em voz",
        "quero ouvir", "audio por favor", "mande audio", "manda audio",
        "gere o audio", "me manda em audio",
    ]
    return any(t in norm for t in triggers) or norm.startswith("fale ")
