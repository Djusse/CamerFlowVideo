"""Lecture des scripts renvoyés par les LLM du parcours manuel.

Les templates de ``/templates`` imposent un objet
``{"scenes": [...], "legende": "..."}`` alors que le parcours manuel persiste un
tableau de scènes. Les générateurs se contentaient d'un ``re.search(r'\\[.*\\]')``,
ce qui échoue dès que la légende contient un crochet : la réponse brute était
alors stockée telle quelle comme script. Ce module centralise une lecture qui
accepte les deux formes, ainsi que les dicts Python renvoyés par certains
modèles.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Optional

from app.services.llm_json import loads_llm_structured

logger = logging.getLogger(__name__)

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)
_HASHTAG_RE = re.compile(r"#\w+")
_NARRATION_KEYS = ("narration", "script", "text", "texte")

# Texte d'exemple des prompts : un modèle qui le recopie n'a rien produit.
_PLACEHOLDER_NARRATIONS = {"texte voix off et défilant"}


def _narration_of(item: Any) -> str:
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        for key in _NARRATION_KEYS:
            value = item.get(key)
            if isinstance(value, str) and value.strip():
                return value
    return ""


def parse_scenes(raw_text: str) -> Optional[list[dict]]:
    """Retourne les scènes exploitables, ou ``None`` si la réponse est inutilisable.

    Les hashtags sont retirés des narrations : ils appartiennent à la légende de
    publication, jamais à la voix off.
    """
    cleaned = _THINK_RE.sub("", raw_text or "").strip()
    payload = loads_llm_structured(cleaned)

    items: Optional[list] = None
    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict) and isinstance(payload.get("scenes"), list):
        items = payload["scenes"]

    if not items:
        return None

    scenes: list[dict] = []
    for position, item in enumerate(items, start=1):
        narration = _HASHTAG_RE.sub("", _narration_of(item)).strip()
        if not narration or narration.lower() in _PLACEHOLDER_NARRATIONS:
            continue
        title = ""
        index: Any = position
        if isinstance(item, dict):
            title = str(item.get("title") or "").strip()
            index = item.get("index", position)
        scenes.append({
            "index": index,
            "title": title or f"Séquence {position}",
            "narration": narration,
        })

    return scenes or None
