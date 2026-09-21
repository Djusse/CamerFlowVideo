"""Parse les sorties structurées des LLM (JSON strict ou dict Python)."""

from __future__ import annotations

import ast
import json
import re
from typing import Any, Optional

_MD_FENCE_RE = re.compile(
    r"```(?:json)?\s*([\[{].*?[\]}])\s*```",
    re.DOTALL,
)
_TRUE_FALSE_NONE_RE = re.compile(r"\b(True|False|None)\b")
_SINGLE_QUOTED_KEY_RE = re.compile(r"(?<![\\w])'([A-Za-z_][A-Za-z0-9_]*)'\s*:")
_SINGLE_QUOTED_VALUE_RE = re.compile(r":\s*'((?:\\'|[^'])*)'")


def extract_json_block(text: str) -> str:
    """Extrait le premier bloc objet/tableau, y compris d'une fence markdown."""
    source = text or ""
    md_match = _MD_FENCE_RE.search(source)
    if md_match:
        return md_match.group(1)

    stripped = source.lstrip()
    if stripped.startswith("["):
        array_match = re.search(r"\[.*\]", source, re.DOTALL)
        if array_match:
            return array_match.group(0)

    brace_match = re.search(r"\{.*\}", source, re.DOTALL)
    if brace_match:
        return brace_match.group(0)

    array_match = re.search(r"\[.*\]", source, re.DOTALL)
    if array_match:
        return array_match.group(0)

    return source


def looks_like_structured_payload(text: str) -> bool:
    """Vrai si le texte ressemble à un objet/tableau JSON ou Python."""
    stripped = (text or "").lstrip()
    return stripped.startswith("{") or stripped.startswith("[")


def salvage_objects(text: str) -> list[dict]:
    """Récupère les objets JSON complets d'une sortie tronquée.

    Un modèle qui atteint sa limite de tokens renvoie un JSON inachevé :
    l'objet englobant est illisible, mais les scènes déjà écrites le sont.
    On décode donc chaque ``{`` indépendamment et on ignore le dernier objet
    incomplet plutôt que de perdre tout le contenu.
    """
    source = text or ""
    decoder = json.JSONDecoder()
    objects: list[dict] = []
    position = 0

    while True:
        start = source.find("{", position)
        if start == -1:
            return objects
        try:
            parsed, end = decoder.raw_decode(source, start)
        except ValueError:
            position = start + 1
            continue
        if isinstance(parsed, dict):
            objects.append(parsed)
        position = max(end, start + 1)


def loads_llm_structured(text: str) -> Optional[Any]:
    """Charge un objet structuré renvoyé par un LLM.

    Les modèles (surtout Groq / YouTube) renvoient parfois un dict Python
    (`'scenes': ...`) au lieu de JSON strict. On tente JSON, puis
    ``ast.literal_eval``, puis une normalisation légère des quotes.
    """
    block = extract_json_block(text)
    if not block or not block.strip():
        return None

    try:
        return json.loads(block)
    except (json.JSONDecodeError, TypeError, ValueError):
        pass

    try:
        parsed = ast.literal_eval(block)
    except (ValueError, SyntaxError, MemoryError, TypeError):
        parsed = None
    if parsed is not None:
        return parsed

    normalized = _TRUE_FALSE_NONE_RE.sub(
        lambda match: {"True": "true", "False": "false", "None": "null"}[match.group(1)],
        block,
    )
    normalized = _SINGLE_QUOTED_KEY_RE.sub(r'"\1":', normalized)
    normalized = _SINGLE_QUOTED_VALUE_RE.sub(
        lambda match: ': "' + match.group(1).replace('\\"', '"').replace("\\'", "'").replace('"', '\\"') + '"',
        normalized,
    )
    try:
        return json.loads(normalized)
    except (json.JSONDecodeError, TypeError, ValueError):
        return None
