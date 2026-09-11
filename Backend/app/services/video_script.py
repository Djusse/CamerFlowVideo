"""Séparation des narrations validées et des métadonnées de publication."""

import json
import re


def narration_from_content(content: str) -> str:
    """Lit les formats historiques sans réécrire le texte validé.

    Les titres et descriptions visuelles des scènes ne sont jamais prononcés.
    Un contenu ambigu est refusé plutôt que remplacé silencieusement par l'IA.
    """
    try:
        payload = json.loads(content)
    except json.JSONDecodeError:
        if content.lstrip().startswith(("[", "{")):
            raise ValueError("Script JSON invalide : corrigez et validez le script.")
        narration = content
    else:
        if isinstance(payload, dict):
            payload = payload.get("scenes", payload.get("script"))
        if isinstance(payload, str):
            narration = payload
        elif isinstance(payload, list) and payload and all(
            isinstance(scene, dict) and isinstance(scene.get("narration"), str)
            for scene in payload
        ):
            narration = "\n".join(scene["narration"] for scene in payload)
        else:
            raise ValueError("Le script doit contenir des scènes avec une narration.")
    if not narration.strip():
        raise ValueError("Le script validé ne contient aucune narration.")
    if re.search(r"(?<!\w)#\w+|(?im:^\s*(?:légende|legende|caption|hashtags)\s*:)", narration):
        raise ValueError(
            "La narration contient une légende ou des hashtags. Déplacez-les dans "
            "les termes de publication puis validez à nouveau le script."
        )
    return narration


#: Champs IA qui portent réellement la légende de publication.
#: Le CTA (appel à l'action) n'en fait jamais partie : la légende est le
#: message publié avec le post, pas l'incitation à l'action qui l'accompagne.
LEGENDE_KEYS = (
    "legende",
    "légende",
    "caption",
    "description",
    "message",
)

#: Champs qui portent les hashtags validés.
HASHTAGS_KEYS = ("hashtags_suggeres", "hashtags")


def _first_text(source: dict, keys: tuple) -> str:
    """Renvoie la première valeur texte non vide parmi ``keys``.

    Les listes sont jointes par un espace (les hashtags sont parfois validés
    sous forme de tableau).
    """
    for key in keys:
        value = (source or {}).get(key)
        if isinstance(value, list):
            value = " ".join(str(item) for item in value if item)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def legende_caption_from_terms(terms: dict) -> str:
    """Retourne la légende fournie par l'IA dans les termes validés.

    Seuls les champs de légende générés par l'IA sont lus. Le CTA
    (``appel_action`` / ``cta``) est volontairement ignoré : il ne doit
    jamais être publié à la place de la légende.
    """
    return _first_text(terms, LEGENDE_KEYS)


def hashtags_from_terms(terms: dict) -> str:
    """Retourne les hashtags validés, prêts à être concaténés à la légende."""
    return _first_text(terms, HASHTAGS_KEYS)


def merge_caption_hashtags(caption: str, hashtags: str) -> str:
    """Assemble la légende et les hashtags séparés par une ligne vide."""
    return "\n\n".join(
        part for part in ((caption or "").strip(), (hashtags or "").strip()) if part
    )


def fallback_legende(source: str, limit: int = 250) -> str:
    """Repli déterministe quand aucune légende IA n'est disponible.

    Reprend le début du texte source (narration ou message) sur une frontière
    de mot afin de ne jamais publier une légende vide.
    """
    text = " ".join((source or "").split())
    if not text:
        return ""
    if len(text) <= limit:
        return text
    truncated = text[:limit]
    last_space = truncated.rfind(" ")
    if last_space > limit // 3:
        truncated = truncated[:last_space]
    return truncated.rstrip(" ,;:.") + "…"


def publication_legende(terms: dict, source: str = "") -> str:
    """Légende finale à publier : IA d'abord, repli sur le contenu ensuite.

    La légende accompagne toujours la publication. Elle provient de l'IA
    (champs ``legende`` / ``caption`` des termes validés) ; à défaut, un repli
    déterministe construit depuis ``source`` évite une légende vide.
    """
    caption = legende_caption_from_terms(terms)
    if not caption:
        caption = fallback_legende(source)
    return merge_caption_hashtags(caption, hashtags_from_terms(terms))


def publication_caption(terms: dict) -> str:
    """Légende de publication (légende IA + hashtags).

    Le CTA n'est jamais utilisé comme repli : une légende absente doit être
    fournie par l'IA, jamais remplacée par l'appel à l'action.
    """
    return merge_caption_hashtags(
        legende_caption_from_terms(terms),
        hashtags_from_terms(terms),
    )