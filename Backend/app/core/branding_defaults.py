"""
Source unique des valeurs par défaut du branding.

Ce module centralise TOUTES les valeurs par défaut de l'identité visuelle
(identité institutionnelle, couleurs, police, logos). Il est importé par :

- le modèle `CompanyBranding` (defaults de colonnes) ;
- le schéma `BrandingBase` (defaults Pydantic) ;
- l'endpoint `branding.py` (création / restauration) ;
- le service `branding_seed.py` (seed idempotent).

Objectif : garantir qu'AUCUNE valeur par défaut n'est perdue, même après un
vidage complet de la base de données, et éviter les copies divergentes.
"""

import os
from typing import Dict

# --- Identité institutionnelle + style (valeurs par défaut historiques) ---
DEFAULT_BRANDING: Dict[str, str] = {
    "company_name": "Megasoft",
    "tagline": "amour, justice et intégrité",
    "website": "www.megasoftcm.com",
    "email": "megasoft@megasoftcm.com",
    "phone": "(+237) 222 318 123",
    "secondary_phone": "657 355 858",
    "address": "YAOUNDE - PO BOX: 7136",
    "primary_color": "#ffffff",
    "secondary_color": "#000000",
    "text_color": "#ffffff",
    "background_color": "#000000",
    "font_family": "Roboto",
}

# --- Couleurs vidéo par défaut (fond noir / texte blanc) ---
DEFAULT_COLORS: Dict[str, str] = {
    "background_color": "#000000",
    "text_color": "#ffffff",
}

# --- Logos par défaut livrés avec l'application ---
# Le logo « blanc » (pensé pour un fond sombre) est le logo actif par défaut.
DEFAULT_LOGO_FILES: Dict[str, str] = {
    "blanc": "logo_pour_fond_blanc.png",
    "noir": "logo_pour_fond_noir.png",
}

# Logo actif par défaut : variante prévue pour un fond sombre.
DEFAULT_LOGO_KEY = "noir"

# --- Fonds vidéo par défaut livrés avec l'application ---
DEFAULT_BACKGROUND_FILES = {
    "fond1": "fond1.jpeg",
    "fond2": "fond2.jpeg",
}
DEFAULT_BACKGROUND_KEY = "fond1"
BACKGROUND_FORMATS = ("portrait", "square", "landscape")

# --- Dossier des assets branding côté backend (autonome, sans dépendre du frontend) ---
BRANDING_ASSETS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "assets",
    "branding",
)
BACKGROUND_ASSETS_DIR = os.path.join(BRANDING_ASSETS_DIR, "backgrounds")


def default_value_for(field: str):
    """Retourne la valeur par défaut associée à un champ, ou None si inconnu."""
    return DEFAULT_BRANDING.get(field)
