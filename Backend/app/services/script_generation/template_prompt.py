"""Construit un prompt Pipeline V2 depuis les templates /templates pour le parcours manuel."""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.services.prompt_template_service import PromptTemplateService

logger = logging.getLogger(__name__)

_VAR_RE = re.compile(r"\{\{(\w+)\}\}")

# Chaque clé extraite par le SourceAnalyzer alimente les variables des
# templates. Les grilles de termes n'emploient pas le vocabulaire des templates
# (« nom_service » côté grille, « nom_produit » côté template) : sans cette
# table, le bloc de données envoyé à l'IA restait vide pour toutes les
# catégories autres que LOGICIEL.
_TERM_TO_TEMPLATE_VARS = {
    # Logiciel / SaaS — doc1
    "nom_produit": ("nom_produit", "nom_formation"),
    "probleme": ("probleme", "probleme_resolu"),
    "solution": ("solution", "solution_proposee"),
    "benefice": ("benefice", "benefice_principal"),
    "cta": ("cta", "appel_action"),
    "hashtags": ("hashtags", "hashtags_suggeres"),
    "preuve": ("preuve", "preuve_chiffree"),
    "temoignage": ("temoignage", "temoignage_client"),
    "differentiant": ("differentiant", "argument_differenciant"),
    "ton": ("ton", "ton_souhaite"),
    # Produit physique — réutilise les templates logiciel
    "probleme_resolu": ("probleme", "probleme_resolu"),
    "caracteristique_cle": ("solution", "solution_proposee"),
    "offre_speciale": ("differentiant", "argument_differenciant"),
    "garantie": ("preuve", "preuve_chiffree"),
    # Service / conseil — réutilise les templates logiciel
    "nom_service": ("nom_produit", "nom_entreprise"),
    "expertise": ("solution", "solution_proposee", "valeur_ajoutee"),
    "resultat_client": ("benefice", "benefice_principal", "resultat_obtenu"),
    "methodologie": ("differentiant", "argument_differenciant"),
    # Formation — doc2
    "nom_formation": ("nom_formation", "nom_produit"),
    "promesse": ("transformation", "benefice", "benefice_principal"),
    "bonus": ("differentiant", "argument_differenciant"),
}

_CATEGORY_TO_CONTENT = {
    "LOGICIEL": "logiciel",
    "FORMATION": "formation",
    "SERVICE": "logiciel",
    "PRODUIT": "logiciel",
}


def _normalize_platform(platform: str) -> str:
    mapping = {
        "tiktok": "TikTok",
        "facebook": "Facebook",
        "linkedin": "LinkedIn",
        "youtube": "YouTube",
    }
    return mapping.get((platform or "").strip().lower(), platform or "TikTok")


def build_manual_script_prompt(
    db: Session,
    generation_params: Dict[str, Any],
    source_text: str,
) -> Optional[str]:
    """Retourne le body template injecté, ou None si aucun template ne correspond."""
    category = str(generation_params.get("category") or "LOGICIEL").upper()
    type_contenu = _CATEGORY_TO_CONTENT.get(category, "logiciel")
    platforms = generation_params.get("platforms") or []
    platform = _normalize_platform(platforms[0] if platforms else "TikTok")
    publication_type = generation_params.get("publication_type") or "video"

    service = PromptTemplateService()
    template = service.find_for_row(
        db=db,
        type_contenu=type_contenu,
        plateforme=platform,
        publication_type=publication_type,
    )
    if template is None:
        logger.warning(
            "Aucun template /templates pour type_contenu=%s plateforme=%s publication_type=%s",
            type_contenu,
            platform,
            publication_type,
        )
        return None

    values: Dict[str, str] = {
        "duree": str(generation_params.get("duration_target_sec") or ""),
        "plateforme": platform,
        "type_contenu": type_contenu,
        "source_text": (source_text or "")[:8000],
    }
    terms = generation_params.get("extracted_terms") or {}
    if isinstance(terms, dict):
        # Les clés extraites priment sur les alias : une valeur directe ne doit
        # jamais être écrasée par la retombée d'une autre clé.
        for key, value in terms.items():
            text = "" if value is None else str(value).strip()
            if text:
                values[key] = text
        for key, value in terms.items():
            text = "" if value is None else str(value).strip()
            if not text:
                continue
            for target in _TERM_TO_TEMPLATE_VARS.get(key, ()):
                values.setdefault(target, text)

    missing: list[str] = []

    def _replace(match: re.Match[str]) -> str:
        name = match.group(1)
        value = values.get(name, "")
        if not value:
            missing.append(name)
        return value

    prompt = _VAR_RE.sub(_replace, template.body or "")

    logger.info(
        "build_manual_script_prompt : template=%r (catégorie=%s, plateforme=%s, "
        "type=%s, %d caractères)",
        template.name,
        type_contenu,
        platform,
        publication_type,
        len(prompt),
    )
    if missing:
        # Même diagnostic que le RoutingEngine du mode Excel : une variable vide
        # appauvrit le prompt sans erreur visible.
        logger.warning(
            "build_manual_script_prompt : variables sans valeur dans %r — %s",
            template.name,
            ", ".join(sorted(set(missing))),
        )

    return (
        prompt
        + "\n\nCONTENU SOURCE À EXPLOITER:\n"
        + (source_text or "")[:12000]
        + "\n\nRéponds uniquement avec le JSON demandé par le template."
    )
