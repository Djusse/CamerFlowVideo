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


def publication_caption(terms: dict) -> str:
    caption = (
        terms.get("legende")
        or terms.get("légende")
        or terms.get("caption")
        or terms.get("appel_action")
        or terms.get("cta")
        or ""
    )
    hashtags = terms.get("hashtags_suggeres") or terms.get("hashtags") or ""
    if isinstance(hashtags, list):
        hashtags = " ".join(hashtags)
    return "\n\n".join(str(value) for value in (caption, hashtags) if value)