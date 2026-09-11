"""
VideoComposer — CamerFlow Pipeline V2
======================================

Compose une vidéo finale à partir des couches suivantes :
  1. Fond  : image téléchargée ou dégradé programmatique
  2. Branding : voile semi-transparent + logo positionné
  3. Texte : segments synchronisés sur les timings TTS
  4. Audio : MP3 Edge TTS intégré

Résolutions supportées :
  TikTok   → 1080×1920 (9:16)
  Facebook → 1080×1080 (1:1)
  LinkedIn → 1920×1080 (16:9)
  YouTube  → 1920×1080 (16:9)

Requirements : 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7, 7.8, 7.9
"""

from __future__ import annotations

import logging
import os
import tempfile
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, List, Optional

if TYPE_CHECKING:
    from app.services.storage_service import StorageService

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Optional MoviePy import — guarded so the app can start even if the package
# is not yet installed.
# ---------------------------------------------------------------------------
try:
    from moviepy.editor import (
        AudioFileClip,
        ColorClip,
        CompositeVideoClip,
        ImageClip,
        TextClip,
    )
    from moviepy.video import fx as vfx

    _MOVIEPY_AVAILABLE = True
except ImportError as _mp_err:  # pragma: no cover
    _MOVIEPY_AVAILABLE = False
    _MP_IMPORT_ERROR = (
        f"MoviePy n'est pas installé ({_mp_err}). "
        "Installez-le avec : pip install moviepy==1.0.3"
    )

# ---------------------------------------------------------------------------
# Font utilities
# ---------------------------------------------------------------------------
from app.utils.font_utils import FONTS_CACHE_DIR, get_font_path  # noqa: E402

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
# Source unique de vérité des formats par plateforme (résolution, fps, ratio).
# Toute constante dérivée (RESOLUTIONS, dimensions, profils de layout…) doit
# être calculée à partir de ce dictionnaire afin d'éviter toute contradiction.
PLATFORM_FORMATS: dict[str, dict[str, Any]] = {
    "TikTok": {"width": 1080, "height": 1920, "fps": 30, "ratio": "9:16"},   # Portrait
    "Facebook": {"width": 1080, "height": 1080, "fps": 30, "ratio": "1:1"},  # Carré
    "LinkedIn": {"width": 1920, "height": 1080, "fps": 30, "ratio": "16:9"},  # Paysage
    "YouTube": {"width": 1920, "height": 1080, "fps": 30, "ratio": "16:9"},  # Paysage
}

# Dérivé de PLATFORM_FORMATS : supprime la duplication historiquement
# contradictoire (Facebook était 1080×1920 ici et 1080×1080 là).
RESOLUTIONS: dict[str, tuple[int, int]] = {
    platform: (config["width"], config["height"])
    for platform, config in PLATFORM_FORMATS.items()
}

_DEFAULT_RESOLUTION = (1080, 1920)


# ---------------------------------------------------------------------------
# Dataclass
# ---------------------------------------------------------------------------


@dataclass
class VideoCompositionParams:
    """Paramètres d'entrée pour la composition vidéo."""

    script: str
    timings: List[Any]  # List[WordTiming] from srt_generator / tts_service
    audio_url: str  # URL MinIO du MP3
    publication_type: str  # "video"
    plateforme_cible: str  # "TikTok" | "Facebook" | "LinkedIn" | "YouTube"
    audio_duration_ms: Optional[int] = None  # durée complète mesurée par le TTS

    # Compatibilité avec les anciens appelants. La légende est destinée au
    # caption de publication et n'est volontairement jamais rendue dans la
    # vidéo.
    legende: Optional[str] = None

    # Branding & Header
    title: Optional[str] = None
    primary_color: str = "#1a1a2e"
    secondary_color: str = "#16213e"
    background_image_url: Optional[str] = None
    logo_url: Optional[str] = None
    branding_data: Optional[dict] = field(default=None)

    # Qualité vidéo choisie par l'utilisateur ("test" | "low" | "medium" | "high").
    # Priorité : quality_mode > VIDEO_QUALITY_MODE (.env) > "test".
    quality_mode: Optional[str] = None


# ---------------------------------------------------------------------------
# Helper — hex color → RGB tuple
# ---------------------------------------------------------------------------


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    """Convertit une couleur hexadécimale (#RRGGBB) en tuple RGB."""
    hex_color = hex_color.lstrip("#")
    if len(hex_color) != 6:
        return (26, 26, 46)  # fallback to primary_color default
    r = int(hex_color[0:2], 16)
    g = int(hex_color[2:4], 16)
    b = int(hex_color[4:6], 16)
    return (r, g, b)


def _resolve_quality_mode(
    requested: Optional[str],
    quality_modes: "dict[str, dict]",
    env_value: Optional[str] = None,
) -> tuple[str, str]:
    """
    Arbitre le mode de qualité à utiliser pour une composition.

    Priorité :
        1. `requested` (choix explicite de l'utilisateur, ex. VideoSettings) ;
        2. `env_value` (variable d'environnement VIDEO_QUALITY_MODE) ;
        3. "test" (défaut de l'application).

    Un mode utilisateur inconnu est journalisé puis ignoré au profit de la
    variable d'environnement, elle-même remplacée par "test" si invalide.

    Retourne un couple (mode_retenu, source) où `source` vaut
    "user", "user-env-fallback", "env" ou "default".
    """
    quality_mode: Optional[str] = None
    quality_source = "default"

    if requested:
        candidate = str(requested).lower()
        if candidate in quality_modes:
            quality_mode = candidate
            quality_source = "user"
        else:
            logger.warning(
                "Mode qualité utilisateur invalide '%s', repli sur .env", requested
            )

    if quality_mode is None:
        fallback = (env_value or "").strip().lower()
        if fallback in quality_modes:
            quality_mode = fallback
            quality_source = (
                "env" if requested is None or str(requested).strip() == ""
                else "user-env-fallback"
            )
        else:
            quality_mode = "test"
            quality_source = "default"

    logger.info("Mode qualité retenu : %s (source: %s)", quality_mode, quality_source)
    return quality_mode, quality_source


# ---------------------------------------------------------------------------
# Retour à la ligne équilibré (titre, coordonnées, sous-titres)
# ---------------------------------------------------------------------------
#
# Le retour à la ligne « glouton » historique remplit chaque ligne au maximum
# avant de passer à la suivante. Sur un texte comme :
#     « ... structurer vos équipes commerciales Chaque instant compte »
# cela laisse un mot unique (« Chaque ») orphelin sur sa propre ligne, en
# plein milieu d'une phrase — visuellement une accroche coupée en deux.
#
# ``_wrap_balanced`` conserve le même nombre de lignes que l'algorithme glouton
# (donc jamais plus grand, jamais rogné) mais répartit les mots plus
# uniformément entre elles, en cherchant la largeur de référence minimale qui
# ne fait pas apparaître de ligne supplémentaire — le même principe que
# `text-wrap: balance` en CSS.


def _greedy_wrap_words(words, measure_fn, max_width) -> "List[List[str]]":
    """Retour à la ligne glouton — brique de base de ``_wrap_balanced``.

    Jamais utilisé seul pour le rendu final : c'est cet algorithme qui produit
    le défaut du mot orphelin que ``_wrap_balanced`` corrige.
    """
    lines: List[List[str]] = []
    current: List[str] = []
    for word in words:
        candidate = current + [word]
        if not current or measure_fn(" ".join(candidate)) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = [word]
    if current:
        lines.append(current)
    return lines


def _wrap_balanced(words: "List[str]", measure_fn, max_width: float) -> "List[str]":
    """Découpe une liste de mots en lignes équilibrées, sans orphelin évitable.

    Le nombre de lignes retenu est celui du retour à la ligne glouton avec
    ``max_width`` (donc jamais plus). Parmi toutes les façons de découper les
    mots en ce même nombre de lignes sans qu'aucune ne dépasse
    ``max_width``, une programmation dynamique choisit celle qui minimise la
    somme des largeurs au carré (donc la plus équilibrée) — avec une forte
    pénalité si la toute dernière ligne ne contient qu'un seul mot. Un
    réarrangement qui évite l'orphelin est donc **toujours préféré** dès
    qu'il existe, quelle que soit sa répartition par ailleurs.

    Un texte d'un seul mot reste sur une seule ligne (aucun réarrangement
    n'est possible). Un mot dont la largeur dépasse ``max_width`` conserve
    tout de même sa propre ligne (impossible à éviter).
    """
    if not words:
        return []
    if len(words) == 1:
        return [words[0]]

    reference_lines = _greedy_wrap_words(words, measure_fn, max_width)
    k = len(reference_lines)
    if k <= 1:
        return [" ".join(words)]

    n = len(words)
    width_cache: dict[tuple[int, int], float] = {}

    def group_width(start: int, end: int) -> float:
        key = (start, end)
        cached = width_cache.get(key)
        if cached is None:
            cached = measure_fn(" ".join(words[start:end]))
            width_cache[key] = cached
        return cached

    # Une pénalité largement supérieure à toute somme plausible de largeurs au
    # carré : elle ne s'applique qu'à la dernière ligne globale, et domine
    # toujours le critère d'équilibrage pur.
    orphan_penalty = 10.0 ** 12
    INF = float("inf")

    # cost[i][j] : coût minimal pour placer words[:i] en j lignes.
    cost: List[List[float]] = [[INF] * (k + 1) for _ in range(n + 1)]
    prev: List[List[int]] = [[-1] * (k + 1) for _ in range(n + 1)]
    cost[0][0] = 0.0

    for j in range(1, k + 1):
        for i in range(j, n + 1):
            best = INF
            best_m = -1
            for m in range(j - 1, i):
                previous_cost = cost[m][j - 1]
                if previous_cost == INF:
                    continue
                width = group_width(m, i)
                if width > max_width:
                    continue
                is_last_line_globally = j == k and i == n
                penalty = (
                    orphan_penalty
                    if is_last_line_globally and (i - m) == 1
                    else 0.0
                )
                candidate_cost = previous_cost + width * width + penalty
                if candidate_cost < best:
                    best = candidate_cost
                    best_m = m
            cost[i][j] = best
            prev[i][j] = best_m

    if cost[n][k] == INF or prev[n][k] == -1:
        # Ne devrait pas arriver : le glouton garantit la faisabilité à k
        # lignes. Filet de sécurité : conserver le découpage glouton.
        return [" ".join(line) for line in reference_lines]

    splits: List[tuple[int, int]] = []
    i, j = n, k
    while j > 0:
        m = prev[i][j]
        if m < 0:
            return [" ".join(line) for line in reference_lines]
        splits.append((m, i))
        i, j = m, j - 1
    splits.reverse()

    return [" ".join(words[a:b]) for a, b in splits]


def _supersample_factor(scale: float) -> int:
    """Facteur de sur-échantillonnage pour un rendu net des couches texte.

    Le mode de qualité réduit la résolution finale de la vidéo (jusqu'à 25 %
    en mode ``test``, le défaut de l'application). Sans compensation, les
    polices sont rasterisées directement à cette résolution réduite : le
    texte paraît flou/crénelé une fois réaffiché en plein écran.

    On dessine donc les couches de texte (en-tête, coordonnées, sous-titres)
    à un multiple de la résolution cible, puis on les réduit par
    interpolation Lanczos avant de les composer — l'équivalent d'un rendu à
    pleine résolution suivi d'un redimensionnement à l'encodage, localisé aux
    calques où l'aliasing est visible.
    """
    if scale >= 1.0:
        return 1
    if scale >= 0.5:
        return 2
    return 4


# ---------------------------------------------------------------------------
# VideoComposer
# ---------------------------------------------------------------------------


class VideoComposer:
    """
    Assemble les quatre couches vidéo et exporte un fichier MP4 vers MinIO.

    Usage :
        composer = VideoComposer()
        url = composer.compose(params, batch_id, row_id, storage_service)
    """

    FONTS_CACHE_DIR: Path = FONTS_CACHE_DIR
    
    # CORRECTION : Formats vidéo par plateforme (respecter les standards)
    # OPTIMISATION : Modes de qualité configurables via variable d'environnement
    # VIDEO_QUALITY_MODE = "test" | "low" | "medium" | "high"
    
    QUALITY_MODES = {
        "test": {
            # Mode ultra-rapide pour vérifier le pipeline, non destiné à la production.
            "scale": 0.25,  # 25% de la résolution
            "fps": 10,
            "preset": "ultrafast",
            "bitrate": "250k",
        },
        "low": {
            # Mode rapide pour dev/test (3-5x plus rapide)
            "scale": 0.5,  # 50% de la résolution
            "fps": 15,     # 15 FPS
            "preset": "ultrafast",
            "bitrate": "500k",
        },
        "medium": {
            # Mode équilibré (2x plus rapide que high)
            "scale": 0.75,  # 75% de la résolution
            "fps": 24,      # 24 FPS
            "preset": "fast",
            "bitrate": "1500k",
        },
        "high": {
            # Mode qualité maximale (le plus lent)
            "scale": 1.0,   # 100% de la résolution
            "fps": 30,      # 30 FPS
            "preset": "medium",
            "bitrate": "3000k",
        }
    }
    
    # Alias de la source unique module-level (compatibilité des appelants qui
    # utilisent VideoComposer.PLATFORM_FORMATS).
    PLATFORM_FORMATS = PLATFORM_FORMATS
    DEFAULT_FORMAT = {"width": 1080, "height": 1920, "fps": 30, "ratio": "9:16"}  # TikTok par défaut

    RESOLUTIONS: dict[str, tuple[int, int]] = RESOLUTIONS

    # ------------------------------------------------------------------
    # Zones réservées (safe-zones) — ratios de la hauteur
    # ------------------------------------------------------------------
    # Modèle en « flux vertical » : la hauteur est découpée en bandes
    # strictement disjointes et ordonnées, de haut en bas :
    #
    #   band_top → [en-tête] → [sous-titres] → [bande partagée onde + logo]
    #            → band_bottom
    #
    # L'onde et le logo partagent une seule bande basse. Les clés wave_* et
    # logo_* désignent volontairement les mêmes bornes verticales ; la marge
    # entre les éléments est horizontale et calculée par WAVE_LOGO_GAP_*.
    #
    # La marge basse du profil portrait est volontairement plus haute (zone
    # d'interface mobile TikTok) sans concentrer les blocs au centre : l'espace
    # est redistribué à l'en-tête et aux sous-titres.
    LAYOUT_ZONES: dict[str, dict[str, float]] = {
        "portrait": {   # 9:16 — TikTok
            "band_top": 0.03,
            "header_top": 0.03,
            "header_bottom": 0.38,
            "subtitle_top": 0.40,
            "subtitle_bottom": 0.62,
            "wave_top": 0.66,
            "wave_bottom": 0.88,
            "logo_top": 0.66,
            "logo_bottom": 0.88,
            "band_bottom": 0.88,
        },
        "square": {     # 1:1 — Facebook
            "band_top": 0.03,
            "header_top": 0.04,
            "header_bottom": 0.40,
            "subtitle_top": 0.42,
            "subtitle_bottom": 0.64,
            "wave_top": 0.68,
            "wave_bottom": 0.90,
            "logo_top": 0.68,
            "logo_bottom": 0.90,
            "band_bottom": 0.90,
        },
        "landscape": {  # 16:9 — LinkedIn
            # Bande d'en-tête élargie (0.32 → 0.39) : avec un titre de trois
            # lignes et l'intégralité des coordonnées (7 champs), le bloc
            # mesuré (≈ 391 px sur 1080) ne tenait pas dans 0.29 de hauteur et
            # était rogné par le garde-fou. La bande sous-titres est décalée
            # d'autant tout en conservant l'ordre disjoint des six bandes.
            "band_top": 0.02,
            "header_top": 0.03,
            "header_bottom": 0.41,
            "subtitle_top": 0.42,
            "subtitle_bottom": 0.62,
            "wave_top": 0.68,
            "wave_bottom": 0.94,
            "logo_top": 0.68,
            "logo_bottom": 0.94,
            "band_bottom": 0.94,
        },
        "youtube": {    # 16:9 — YouTube : en-tête agrandi, coordonnées entières
            # La bande en-tête est agrandie et la bande sous-titres décalée vers
            # le bas afin que TOUTES les coordonnées de l'entreprise restent
            # visibles, là où le profil paysage partagé avec LinkedIn les
            # tronquait.
            "band_top": 0.02,
            "header_top": 0.02,
            "header_bottom": 0.42,
            "subtitle_top": 0.45,
            "subtitle_bottom": 0.62,
            "wave_top": 0.68,
            "wave_bottom": 0.92,
            "logo_top": 0.68,
            "logo_bottom": 0.92,
            "band_bottom": 0.92,
        },
    }

    # Plafond de sécurité du nombre de lignes de coordonnées. Il est
    # volontairement élevé : le bloc entreprise est dimensionné par
    # « shrink-to-fit » dans sa bande mesurée, l'abréviation avec ellipsis ne
    # devant intervenir qu'en tout dernier recours.
    MAX_INFO_LINES = 4

    MAX_INFO_LINES_BY_PROFILE: dict[str, int] = {
        "portrait": 12,
        "square": 12,
        "landscape": 12,
        "youtube": 12,
    }

    # ------------------------------------------------------------------
    # Dimensionnement du bloc d'en-tête (titre + coordonnées)
    # ------------------------------------------------------------------
    # Le bloc d'en-tête doit exploiter au mieux sa bande réservée plutôt que
    # de rester bridé à une taille fixe proportionnelle à la seule largeur.
    # On recherche donc, par dichotomie, la plus grande taille de titre qui
    # tient dans ``header_bottom - header_top`` (voir ``_build_branding_overlay_ex``),
    # bornée par ``TITLE_FILL_RATIO`` afin de laisser un peu de respiration —
    # jamais 100 % de la bande, pour ne jamais coller aux sous-titres.
    TITLE_FILL_RATIO = 0.30
    # Taille des coordonnées relative à celle du titre retenu. Volontairement
    # un peu plus généreuse que l'historique 0,65 (décision produit : les
    # coordonnées profitent, elles aussi, de l'agrandissement du bloc).
    INFO_TITLE_RATIO = 0.72
    # Marge horizontale minimale entre le dernier pixel de l'onde et le logo.
    # Elle est proportionnelle à la largeur, avec un plancher pour les modes
    # réduits ; cette valeur est partagée par le rendu et les validations.
    WAVE_LOGO_GAP_RATIO = 0.03
    WAVE_LOGO_GAP_MIN_PX = 12
    # Planchers ABSOLUS (en plus des planchers proportionnels à la largeur) :
    # en-dessous, le texte ne reste plus lisible sur un écran de téléphone,
    # quel que soit le mode de qualité (y compris ``test``, le défaut).
    TITLE_MIN_PT_ABS = 22
    INFO_MIN_PT_ABS = 14
    SUBTITLE_MIN_PT_ABS = 20
    # Ratios typographiques (espacement / taille de police) utilisés pour
    # mesurer ET dessiner l'en-tête — source unique, comme les incréments
    # historiques en pixels absolus qu'ils remplacent.
    TITLE_LINE_GAP_RATIO = 0.25
    TITLE_SEP_GAP_RATIO = 0.35
    SEP_INFO_GAP_RATIO = 0.45
    HEADER_BOTTOM_PAD_RATIO = 0.18
    INFO_LINE_GAP_RATIO = 0.30

    @staticmethod
    def _layout_profile(width: int, height: int) -> str:
        """Classe le format en 'portrait', 'square' ou 'landscape'.

        Une tolérance de 2 % absorbe les arrondis introduits par les modes de
        qualité réduits (scale 0.25 / 0.5 / 0.75) afin que le format carré
        Facebook 1:1 reste correctement détecté à toutes les résolutions.
        """
        if abs(width - height) <= max(width, height) * 0.02:
            return "square"
        return "portrait" if height > width else "landscape"

    @staticmethod
    def _is_youtube(platform: Optional[str]) -> bool:
        """Indique si la plateforme cible est YouTube."""
        return bool(platform) and str(platform).strip().lower() == "youtube"

    @classmethod
    def _zones_profile(
        cls, width: int, height: int, platform: Optional[str] = None
    ) -> str:
        """Profil de zones à appliquer.

        YouTube dispose de son propre profil 16:9 : un en-tête plus compact et
        une bande coordonnées agrandie, distincts du profil paysage partagé
        avec LinkedIn.
        """
        profile = cls._layout_profile(width, height)
        if profile == "landscape" and cls._is_youtube(platform):
            return "youtube"
        return profile

    @classmethod
    def _max_info_lines(cls, profile: str) -> int:
        """Nombre maximal de lignes de coordonnées pour un profil donné.

        Les formats disposant d'un peu d'espace libre dans leur en-tête
        affichent l'intégralité du bloc entreprise ; les profils inconnus
        retombent sur le garde-fou historique ``MAX_INFO_LINES``.
        """
        return cls.MAX_INFO_LINES_BY_PROFILE.get(profile, cls.MAX_INFO_LINES)

    @classmethod
    def _wave_geometry(
        cls, width: int, height: int, platform: Optional[str] = None
    ) -> dict[str, int]:
        """Calcule la géométrie commune de l'onde avant le logo.

        L'onde est centrée dans l'espace disponible entre la marge gauche et
        le gap réservé au logo. Cette méthode est volontairement pure afin que
        les tests et le harnais de validation vérifient exactement la même
        géométrie que le rendu.
        """
        zones = cls.LAYOUT_ZONES[cls._zones_profile(width, height, platform)]
        logo_reserved_w = max(1, int(width * 0.13))
        logo_margin_x = max(1, int(width * 0.04))
        wave_logo_gap = max(
            cls.WAVE_LOGO_GAP_MIN_PX,
            int(width * cls.WAVE_LOGO_GAP_RATIO),
        )
        wave_margin_x = max(1, int(width * 0.04))
        area_left = wave_margin_x
        area_right = max(
            area_left + 1,
            width - logo_margin_x - logo_reserved_w - wave_logo_gap,
        )
        area_width = max(1, area_right - area_left)
        wave_width = max(1, min(int(width * 0.42), area_width))
        wave_x = area_left + max(0, (area_width - wave_width) // 2)
        wave_height = max(1, int(height * 0.035))
        band_top = int(height * zones["wave_top"])
        band_bottom = int(height * zones["wave_bottom"])
        center_y = (band_top + band_bottom) // 2
        return {
            "x": wave_x,
            "y": max(0, center_y - wave_height // 2),
            "width": wave_width,
            "height": wave_height,
            "area_left": area_left,
            "area_right": area_right,
            "gap": wave_logo_gap,
        }

    # ------------------------------------------------------------------
    # Layer 1 — Background
    # ------------------------------------------------------------------

    def _build_background(
        self,
        width: int,
        height: int,
        background_image_url: Optional[str],
        primary_color: str,
        secondary_color: str,
        background_color: Optional[str] = None,
    ) -> "ImageClip":
        """
        Construit le clip de fond.

        - Si `background_image_url` est fourni : télécharge l'image et la
          redimensionne en mode « cover » pour couvrir exactement (width × height).
        - Sinon : génère un dégradé vertical entre `primary_color` et
          `secondary_color` sous forme de tableau numpy (height, width, 3).

        Returns:
            ImageClip (sans durée — sera fixée dans compose()).
        """
        import numpy as np
        from PIL import Image

        if not _MOVIEPY_AVAILABLE:
            raise ImportError(_MP_IMPORT_ERROR)

        if background_image_url:
            try:
                import httpx

                logger.info("VideoComposer: téléchargement du fond depuis %s", background_image_url)
                with httpx.Client(follow_redirects=True, timeout=30.0) as client:
                    response = client.get(background_image_url)
                    response.raise_for_status()

                from io import BytesIO

                img = Image.open(BytesIO(response.content)).convert("RGB")

                # Redimensionner en mode « cover » (crop centré)
                img_ratio = img.width / img.height
                target_ratio = width / height

                if img_ratio > target_ratio:
                    # Image plus large — recadrer horizontalement
                    new_height = height
                    new_width = int(img.height * target_ratio) if height > 0 else width
                    # Scale to height first
                    scale_factor = height / img.height
                    img = img.resize(
                        (int(img.width * scale_factor), height),
                        Image.LANCZOS,
                    )
                    left = (img.width - width) // 2
                    img = img.crop((left, 0, left + width, height))
                else:
                    # Image plus haute — recadrer verticalement
                    scale_factor = width / img.width
                    img = img.resize(
                        (width, int(img.height * scale_factor)),
                        Image.LANCZOS,
                    )
                    top = (img.height - height) // 2
                    img = img.crop((0, top, width, top + height))

                return ImageClip(np.array(img))

            except Exception as exc:
                logger.warning(
                    "VideoComposer: impossible de télécharger l'image de fond (%s). "
                    "Basculement vers le dégradé programmatique.",
                    exc,
                )

        # --- Fond uni de la charte, ou dégradé historique ---
        if background_color:
            rgb = np.array(_hex_to_rgb(background_color), dtype=np.uint8)
            solid = np.empty((height, width, 3), dtype=np.uint8)
            solid[:, :] = rgb
            return ImageClip(solid)

        rgb_top = np.array(_hex_to_rgb(primary_color), dtype=np.uint8)
        rgb_bottom = np.array(_hex_to_rgb(secondary_color), dtype=np.uint8)

        # Interpolation verticale
        t = np.linspace(0.0, 1.0, height).reshape(height, 1, 1)
        gradient = ((1 - t) * rgb_top + t * rgb_bottom).astype(np.uint8)
        gradient = np.broadcast_to(gradient, (height, width, 3)).copy()

        return ImageClip(gradient)

    # ------------------------------------------------------------------
    # Layer 2 — Branding overlay (veil + logo)
    # ------------------------------------------------------------------

    def _build_branding_overlay_ex(
        self,
        width: int,
        height: int,
        logo_url: Optional[str],
        title: Optional[str] = None,
        branding_data: Optional[dict] = None,
        platform: Optional[str] = None,
        quality_scale: float = 1.0,
        # CORRECTION : legende retiré - pas nécessaire pour la composition vidéo
    ) -> tuple["CompositeVideoClip", int]:
        """
        Construit la couche de branding :
          - Voile semi-transparent noir (50 % opacité) couvrant toute la surface
          - En-tête centré : titre (product title) + séparateur + infos entreprise,
            dimensionnés pour occuper le maximum de leur bande réservée.
          - Logo PNG (si disponible) positionné en bas à droite avec 5 % de marge

        Ne lève jamais d'exception si le logo est absent ou inaccessible.

        ``quality_scale`` est le facteur d'échelle du mode de qualité choisi
        (1.0 en ``high``, 0.25 en ``test``…) : il pilote le sur-échantillonnage
        du texte (voir :func:`_supersample_factor`) pour un rendu net à toute
        résolution, indépendamment de la taille finale de la vidéo.

        Returns:
            Un couple ``(clip, header_bottom)`` où ``header_bottom`` est l'ordonnée
            (en pixels) du bas réel de l'en-tête. Cette valeur est transmise à la
            couche de sous-titres pour garantir l'absence de chevauchement.
        """
        if not _MOVIEPY_AVAILABLE:
            raise ImportError(_MP_IMPORT_ERROR)

        import numpy as np
        from PIL import Image, ImageDraw, ImageFont

        def _load_font(path: str, size: float):
            try:
                return ImageFont.truetype(path, max(1, int(round(size))))
            except Exception:
                return ImageFont.load_default()

        # --- Voile semi-transparent ---
        veil_rgba = np.zeros((height, width, 4), dtype=np.uint8)
        veil_rgba[:, :, 3] = 120  # 47 % opacité
        veil_clip = ImageClip(veil_rgba, ismask=False)

        clips = [veil_clip]

        # Zones réservées du format courant (portrait / carré / paysage).
        # YouTube dispose de son propre profil (en-tête compact + coordonnées
        # agrandies) au lieu du profil paysage partagé avec LinkedIn.
        zones_profile = self._zones_profile(width, height, platform)
        zones = self.LAYOUT_ZONES[zones_profile]
        # Bas réel de l'en-tête (valeur de repli si le rendu du header échoue).
        header_bottom_px = int(height * zones["header_top"])

        # --- Bannière d'en-tête (titre + séparateur + infos entreprise, centré, SANS CADRE BLEU) ---
        try:
            # Polices — fallback DejaVu si Roboto absent
            font_bold_p = str(
                get_font_path("Roboto-Bold.ttf")
                or "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
            )

            # Mesureur utilisé pour le découpage et le dessin du texte.
            dummy = ImageDraw.Draw(Image.new("RGBA", (1, 1)))

            def _text_width(text: str, font) -> int:
                bbox = dummy.textbbox((0, 0), text, font=font)
                return bbox[2] - bbox[0]

            def _text_height(text: str, font) -> int:
                bbox = dummy.textbbox((0, 0), text, font=font)
                return bbox[3] - bbox[1]

            # Planchers ABSOLUS + proportionnels à la largeur : en-dessous, le
            # texte cesse d'être lisible sur un écran de téléphone, quel que
            # soit le mode de qualité — y compris "test" (le défaut de
            # l'application). Le bloc d'en-tête grandit ensuite pour exploiter
            # au mieux sa bande réservée (voir ``_fit_header`` ci-dessous),
            # au lieu de rester bridé à une taille fixe proportionnelle à la
            # seule largeur.
            title_min_pt = max(self.TITLE_MIN_PT_ABS, round(width * 0.018))
            info_min_pt = max(self.INFO_MIN_PT_ABS, round(width * 0.012))
            top_margin_ratio = zones["header_top"]
            spacing_unit = max(0.5, width / 1080.0)

            # Titre de la vidéo (nom du produit / titre spécifié, pas la légende complète)
            raw_title = (title or "").strip()
            if not raw_title:
                # CORRECTION : utiliser titre par défaut au lieu de legende
                raw_title = "CAMERFLOW VIDEO"
            video_title = raw_title.upper()
            words_t = video_title.split()

            # Largeur maximale : 90% de la largeur de l'écran
            max_text_width = int(width * 0.90)

            branding = branding_data or {}
            company_lines = [
                value for value in (
                    branding.get("company_name"),
                    branding.get("tagline"),
                    branding.get("website"),
                    branding.get("email"),
                    branding.get("phone"),
                    branding.get("secondary_phone"),
                    branding.get("address"),
                ) if value and str(value).strip()
            ]
            if not company_lines:
                company_lines = ["CamerFlow Video"]

            # Les coordonnées doivent rester dans la largeur disponible et ne
            # pas pousser le bloc sous-titres.
            max_info_width = int(width * 0.86)
            # Chaque format autorise autant de lignes de coordonnées que sa
            # bande d'en-tête le permet : le bloc entreprise exploite l'espace
            # disponible sans jamais franchir la zone réservée.
            max_info_lines = self._max_info_lines(zones_profile)

            def wrap_company_lines(font) -> List[str]:
                """Retour à la ligne équilibré, champ par champ.

                Chaque champ (nom, site, email…) est réparti sur ses propres
                lignes sans mot orphelin évitable (voir ``_wrap_balanced``).
                """
                wrapped: List[str] = []
                for value in company_lines:
                    words = str(value).split()
                    if not words:
                        continue
                    wrapped.extend(
                        _wrap_balanced(
                            words, lambda t, f=font: _text_width(t, f), max_info_width
                        )
                    )

                # Ne jamais supprimer une ligne de coordonnées : la boucle de
                # shrink-to-fit doit réduire la police, pas tronquer le dernier
                # champ. Le plafond reste un garde-fou uniquement pour les
                # profils/appels historiques sans configuration complète.
                if len(wrapped) > max_info_lines and max_info_lines < 7:
                    wrapped = wrapped[:max_info_lines]
                    wrapped[-1] = f"{wrapped[-1].rstrip()}…"
                return wrapped

            header_top_px = int(height * top_margin_ratio)
            header_max_bottom = int(height * zones["header_bottom"])
            header_avail_h = max(1, header_max_bottom - header_top_px)

            # Le bloc d'en-tête doit occuper le plus grand espace possible de
            # sa bande : on cherche par dichotomie la plus grande taille de
            # titre (bornée par ``TITLE_FILL_RATIO`` pour laisser une marge de
            # respiration) pour laquelle il existe une taille de coordonnées
            # qui tient dans la bande. Titre et coordonnées grandissent donc
            # ensemble, au lieu d'une taille fixe proportionnelle à la seule
            # largeur qui laissait un grand vide sous l'en-tête.
            title_pt_ceiling = max(
                title_min_pt, int(header_avail_h * self.TITLE_FILL_RATIO)
            )

            def _fit_header(candidate_title_pt: int, *, enforce_fit: bool):
                """Mesure le bloc en-tête complet pour une taille de titre.

                Retourne ``None`` si, avec ``enforce_fit=True``, le titre
                dépasse 3 lignes ou qu'aucune taille de coordonnées ne permet
                de tenir dans la bande. Avec ``enforce_fit=False`` (utilisé
                uniquement comme filet de sécurité ultime), retourne toujours
                un résultat — le plus compact possible.
                """
                candidate_title_font = _load_font(font_bold_p, candidate_title_pt)
                candidate_lines_title = _wrap_balanced(
                    words_t,
                    lambda t, f=candidate_title_font: _text_width(t, f),
                    max_text_width,
                )
                if len(candidate_lines_title) > 3 and enforce_fit:
                    return None

                candidate_title_heights = [
                    _text_height(lt, candidate_title_font) for lt in candidate_lines_title
                ]
                t_line_gap = max(2, round(candidate_title_pt * self.TITLE_LINE_GAP_RATIO))
                t_sep_gap = max(3, round(candidate_title_pt * self.TITLE_SEP_GAP_RATIO))
                sep_h = max(1, round(2 * spacing_unit))
                sep_info_gap = max(4, round(candidate_title_pt * self.SEP_INFO_GAP_RATIO))
                bottom_pad = max(2, round(candidate_title_pt * self.HEADER_BOTTOM_PAD_RATIO))
                info_pt_start = max(
                    info_min_pt, round(candidate_title_pt * self.INFO_TITLE_RATIO)
                )

                def _measure(info_pt: int):
                    info_font = _load_font(font_bold_p, info_pt)
                    info_lines_c = wrap_company_lines(info_font)
                    info_heights_c = [_text_height(l, info_font) for l in info_lines_c]
                    gap = max(1, round(info_pt * self.INFO_LINE_GAP_RATIO))
                    header_h_c = (
                        sum(candidate_title_heights)
                        + t_line_gap * max(0, len(candidate_title_heights) - 1)
                        + t_sep_gap + sep_h + sep_info_gap
                        + sum(info_heights_c)
                        + gap * max(0, len(info_lines_c) - 1)
                        + bottom_pad
                    )
                    return info_font, info_lines_c, info_heights_c, gap, header_h_c

                def _pack(info_pt, info_font, info_lines_c, info_heights_c, gap, header_h_c):
                    return {
                        "title_pt": candidate_title_pt,
                        "title_font": candidate_title_font,
                        "lines_title": candidate_lines_title,
                        "title_heights": candidate_title_heights,
                        "info_pt": info_pt,
                        "info_font": info_font,
                        "info_lines": info_lines_c,
                        "info_heights": info_heights_c,
                        "line_gap": gap,
                        "header_h": header_h_c,
                        "title_line_gap": t_line_gap,
                        "title_sep_gap": t_sep_gap,
                        "sep_height": sep_h,
                        "sep_info_gap": sep_info_gap,
                        "bottom_pad": bottom_pad,
                    }

                for candidate_info_pt in range(info_pt_start, info_min_pt - 1, -1):
                    info_font, info_lines_c, info_heights_c, gap, header_h_c = _measure(
                        candidate_info_pt
                    )
                    if header_top_px + header_h_c <= header_max_bottom:
                        return _pack(
                            candidate_info_pt, info_font, info_lines_c, info_heights_c, gap, header_h_c
                        )

                if not enforce_fit:
                    # Repli ultime : même le plancher de confort ``info_min_pt``
                    # peut ne pas suffire sur un très petit canevas (mode
                    # ``test``…) avec un bloc entreprise conséquent. On
                    # continue alors de réduire jusqu'à un plancher DUR
                    # (illisible, mais jamais tronqué) plutôt que de laisser
                    # le garde-fou rogner le bloc.
                    hard_info_floor = max(4, round(width * 0.006))
                    last_result = None
                    for candidate_info_pt in range(
                        info_min_pt - 1, hard_info_floor - 1, -1
                    ):
                        info_font, info_lines_c, info_heights_c, gap, header_h_c = _measure(
                            candidate_info_pt
                        )
                        last_result = _pack(
                            candidate_info_pt, info_font, info_lines_c, info_heights_c, gap, header_h_c
                        )
                        if header_top_px + header_h_c <= header_max_bottom:
                            return last_result
                    if last_result is not None:
                        return last_result
                    info_font, info_lines_c, info_heights_c, gap, header_h_c = _measure(
                        info_min_pt
                    )
                    return _pack(
                        info_min_pt, info_font, info_lines_c, info_heights_c, gap, header_h_c
                    )
                return None

            # Filet de sécurité : même le plancher de lisibilité ABSOLU peut
            # ne pas tenir sur un très petit canevas (mode ``test`` à 25 % de
            # résolution, avec un titre très long). Dans ce cas pathologique,
            # on préfère rogner encore la police plutôt que de tronquer ou
            # clamper le bloc — l'absence de troncature prime sur le plancher
            # de confort (qui reste respecté dans tous les cas réalistes).
            hard_floor_pt = max(6, round(width * 0.010))
            fallback_pt = title_min_pt
            best = _fit_header(fallback_pt, enforce_fit=False)
            while (
                best is not None
                and header_top_px + best["header_h"] > header_max_bottom
                and fallback_pt > hard_floor_pt
            ):
                fallback_pt = max(hard_floor_pt, int(fallback_pt * 0.85))
                best = _fit_header(fallback_pt, enforce_fit=False)

            lo, hi = title_min_pt, title_pt_ceiling
            while lo < hi:
                mid = (lo + hi + 1) // 2
                result = _fit_header(mid, enforce_fit=True)
                if result is not None:
                    best = result
                    lo = mid
                else:
                    hi = mid - 1

            assert best is not None, (
                "_fit_header(enforce_fit=False) doit toujours retourner un "
                "résultat (filet de sécurité)"
            )
            title_pt = best["title_pt"]
            title_font = best["title_font"]
            lines_title = best["lines_title"]
            title_heights = best["title_heights"]
            info_pt = best["info_pt"]
            info_font = best["info_font"]
            info_lines = best["info_lines"]
            info_line_heights = best["info_heights"]
            line_gap = best["line_gap"]
            header_h = best["header_h"]
            TITLE_LINE_GAP = best["title_line_gap"]
            TITLE_SEP_GAP = best["title_sep_gap"]
            SEP_HEIGHT = best["sep_height"]
            SEP_INFO_GAP = best["sep_info_gap"]
            HEADER_BOTTOM_PAD = best["bottom_pad"]

            logger.info(
                "VideoComposer: en-tête %dx%d (%s) — titre %dpt (%d ligne(s)), "
                "coordonnées %dpt (%d ligne(s)), hauteur %d/%d px",
                width, height, zones_profile, title_pt, len(lines_title),
                info_pt, len(info_lines), header_h, header_avail_h,
            )

            # Garde-fou : le bas réel de l'en-tête ne peut jamais franchir sa
            # bande réservée (donc jamais mordre sur la zone sous-titres).
            header_bottom_px = header_top_px + header_h
            if header_bottom_px > header_max_bottom:
                logger.warning(
                    "VideoComposer: en-tête (%d px) dépasserait sa zone (%d px) "
                    "pour %dx%d (%s) — clamp appliqué",
                    header_bottom_px,
                    header_max_bottom,
                    width,
                    height,
                    zones_profile,
                )
                header_bottom_px = header_max_bottom
                header_h = max(1, header_max_bottom - header_top_px)

            # Rendu sur-échantillonné : on dessine à un multiple de la
            # résolution cible puis on réduit par interpolation Lanczos, pour
            # un texte net même en mode de qualité réduit (voir
            # ``_supersample_factor``). Le placement (``header_top_px``,
            # ``header_h``) reste inchangé : seule la netteté du rendu varie.
            ss = _supersample_factor(quality_scale)
            render_w = width * ss
            title_font_draw = title_font if ss == 1 else _load_font(font_bold_p, title_pt * ss)
            info_font_draw = info_font if ss == 1 else _load_font(font_bold_p, info_pt * ss)

            header_img = Image.new("RGBA", (render_w, max(1, header_h * ss)), (0, 0, 0, 0))
            draw = ImageDraw.Draw(header_img)
            title_rgb = _hex_to_rgb(branding.get("text_color", "#000000"))

            # 1. Titre (Centré, SANS AUCUN CADRE BLEU/FOND)
            y_t = 0
            for lt in lines_title:
                bb = dummy.textbbox((0, 0), lt, font=title_font_draw)
                tw = bb[2] - bb[0]
                th = bb[3] - bb[1]
                draw.text(((render_w - tw) // 2, y_t), lt, font=title_font_draw, fill=(*title_rgb, 255))
                y_t += th + TITLE_LINE_GAP * ss

            # 2. Ligne de séparation fine centrée
            sep_y = y_t + TITLE_SEP_GAP * ss
            sep_w = int(render_w * 0.45)
            draw.line(
                [((render_w - sep_w) // 2, sep_y), ((render_w + sep_w) // 2, sep_y)],
                fill=(70, 95, 130, 255),
                width=max(1, SEP_HEIGHT * ss),
            )

            # 3. Infos entreprise centrées, SANS CADRE
            y_cursor = sep_y + SEP_INFO_GAP * ss
            for text in info_lines:
                fill_color = (*title_rgb, 255)
                bb = dummy.textbbox((0, 0), text, font=info_font_draw)
                tw = bb[2] - bb[0]
                draw.text(((render_w - tw) // 2, y_cursor), text, font=info_font_draw, fill=fill_color)
                line_height = bb[3] - bb[1]
                y_cursor += line_height + line_gap * ss

            if ss > 1:
                header_img = header_img.resize((width, max(1, header_h)), Image.LANCZOS)

            header_clip = ImageClip(np.array(header_img)).set_position(
                (0, header_top_px)
            )
            clips.append(header_clip)
        except Exception as exc:
            logger.warning("VideoComposer: erreur lors de la création du header: %s", exc)

        # --- Logo ---
        if logo_url:
            try:
                import httpx
                from io import BytesIO

                logger.info("VideoComposer: téléchargement du logo depuis %s", logo_url)
                with httpx.Client(follow_redirects=True, timeout=30.0) as client:
                    response = client.get(logo_url)
                    response.raise_for_status()

                logo_img = Image.open(BytesIO(response.content)).convert("RGBA")

                # Le logo partage la bande basse avec l'onde. Sa taille est
                # réduite si nécessaire pour tenir intégralement dans cette
                # bande, sans jamais recouvrir les sous-titres.
                logo_zone_top = int(height * zones["logo_top"])
                logo_zone_bottom = int(height * zones["logo_bottom"])
                available_logo_h = max(1, logo_zone_bottom - logo_zone_top)

                logo_target_width = int(width * 0.13)
                ratio = logo_target_width / logo_img.width
                logo_target_height = int(logo_img.height * ratio)

                if logo_target_height > available_logo_h:
                    ratio = available_logo_h / max(1, logo_img.height)
                    logo_target_width = max(1, int(logo_img.width * ratio))
                    logo_target_height = available_logo_h

                logo_img = logo_img.resize(
                    (logo_target_width, logo_target_height), Image.LANCZOS
                )

                logo_array = np.array(logo_img)
                logo_clip = ImageClip(logo_array, ismask=False)

                margin_x = int(width * 0.04)
                # Centrage vertical du logo dans la bande commune onde/logo.
                pos_x = width - logo_target_width - margin_x
                pos_y = logo_zone_top + max(0, (available_logo_h - logo_target_height) // 2)

                logo_clip = logo_clip.set_position((pos_x, pos_y))
                clips.append(logo_clip)

            except Exception as exc:
                logger.warning("VideoComposer: impossible de charger le logo (%s).", exc)

        return CompositeVideoClip(clips, size=(width, height)), header_bottom_px

    def _build_branding_overlay(
        self,
        width: int,
        height: int,
        logo_url: Optional[str],
        title: Optional[str] = None,
        branding_data: Optional[dict] = None,
        platform: Optional[str] = None,
    ) -> "CompositeVideoClip":
        """Rétro-compatibilité : retourne uniquement le clip d'overlay.

        Conserve la signature historique attendue par les tests. Les appelants
        ayant besoin du bas réel de l'en-tête utilisent
        :meth:`_build_branding_overlay_ex`.
        """
        clip, _ = self._build_branding_overlay_ex(
            width, height, logo_url, title, branding_data, platform
        )
        return clip

    # ------------------------------------------------------------------
    # Layer 3 — Animated text layer
    # ------------------------------------------------------------------

    def _build_text_layer(
        self,
        width: int,
        height: int,
        script_segments: List[str],
        timings: List[Any],
        font_path: Optional[str],
        text_color: str = "#000000",
        audio_duration_ms: Optional[int] = None,
        header_bottom: Optional[int] = None,
        platform: Optional[str] = None,
        quality_scale: float = 1.0,
    ) -> "CompositeVideoClip":
        """
        Construit la couche de texte animé synchronisé avec les timings TTS.

        Les sous-titres sont positionnés **sous** le bas réel de l'en-tête
        (`header_bottom`) et confinés dans la zone réservée du format. L'onde
        sonore est ancrée sous le bloc de sous-titres, elle-même plafonnée
        avant le début de la zone du logo. Aucun chevauchement n'est donc
        possible, quelle que soit la longueur du titre ou des coordonnées.

        ``platform`` permet d'utiliser les zones YouTube (décalées vers le bas)
        afin que les sous-titres restent sous l'en-tête agrandi.

        ``quality_scale`` pilote le sur-échantillonnage du rendu texte (voir
        ``_supersample_factor``) pour un rendu net à toute résolution.
        """
        if not _MOVIEPY_AVAILABLE:
            raise ImportError(_MP_IMPORT_ERROR)

        from moviepy.video.fx.all import fadein
        from PIL import Image, ImageDraw, ImageFont
        import numpy as np

        font_path_bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

        def _load_font(size: float):
            try:
                return ImageFont.truetype(font_path_bold, max(1, int(round(size))))
            except Exception:
                return ImageFont.load_default()

        # Zones réservées propres au format (portrait / carré / paysage).
        # Pour YouTube, la bande sous-titres est décalée vers le bas afin de
        # tenir compte de l'en-tête agrandi (coordonnées complètes).
        zones = self.LAYOUT_ZONES[self._zones_profile(width, height, platform)]
        subtitle_zone_top = int(height * zones["subtitle_top"])
        subtitle_zone_bottom = int(height * zones["subtitle_bottom"])
        # Bande commune onde/logo, disjointe des sous-titres. Les deux éléments
        # sont séparés horizontalement, jamais par une bande verticale distincte.
        wave_zone_top = int(height * zones["wave_top"])
        wave_zone_bottom = int(height * zones["wave_bottom"])
        # Marge de sécurité entre le bas du header et le haut des sous-titres.
        safe_gap = max(8, int(height * 0.02))
        # Ordonnée d'ancrage des sous-titres : jamais au-dessus du header réel,
        # et jamais au-delà du début de la bande onde/logo. Cette seconde borne
        # est indispensable : le bas du header ne doit pas pouvoir pousser le
        # bloc dans la bande basse.
        anchor_y = max(
            subtitle_zone_top,
            (header_bottom + safe_gap) if header_bottom else subtitle_zone_top,
        )
        anchor_y = min(
            anchor_y,
            subtitle_zone_bottom - 1,
            wave_zone_top - 1,
        )
        # La borne absolue du bloc est le début de la bande onde/logo, et non
        # seulement le bas nominal de la bande sous-titres. Cette borne reste
        # vraie même si un appelant fournit un header très grand ou si le
        # découpage produit plusieurs lignes.
        max_block_h = max(1, wave_zone_top - anchor_y)

        # on part d'une taille généreuse (proportionnelle à la hauteur
        # disponible) plutôt que d'une taille fixe proportionnelle à la seule
        # largeur. Le plancher de confort est dépassable en dernier recours :
        # l'invariant de non-chevauchement prime sur la taille minimale.
        SUBTITLE_MIN_PT = self.SUBTITLE_MIN_PT_ABS
        subtitle_hard_floor = max(1, round(width * 0.004))
        sub_pt = max(SUBTITLE_MIN_PT, int(max_block_h * 0.34))
        sub_pt = min(sub_pt, int(width * 0.10))
        # Ces espacements sont inclus dans la mesure et le dessin. Ils se
        # réduisent avec la bande disponible afin que le plancher de police ne
        # puisse pas, à lui seul, faire déborder le bloc.
        subtitle_line_gap = max(1, min(10, int(max_block_h * 0.04)))
        subtitle_pad = max(1, min(10, int(max_block_h * 0.08)))
        font_obj = _load_font(sub_pt)

        dummy_draw = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
        text_clips: List["ImageClip"] = []
        ss = _supersample_factor(quality_scale)

        def _timing_value(timing: Any, name: str, default: int = 0) -> int:
            value = getattr(timing, name, None) if not isinstance(timing, dict) else timing.get(name)
            try:
                return int(value if value is not None else default)
            except (TypeError, ValueError):
                return default

        # Chaque segment est calé sur les mots correspondants du TTS. Le
        # découpage uniforme donnait un décalage dès que les mots n'avaient pas
        # tous la même durée.
        if script_segments:
            if not timings:
                raise ValueError(
                    "Les timings TTS sont requis pour générer des sous-titres synchronisés."
                )
            sub_y = anchor_y

            word_cursor = 0
            for i, scene_text in enumerate(script_segments):
                if not scene_text.strip():
                    continue

                words = scene_text.split()
                max_w = int(width * 0.88)

                # Réduire progressivement la police si le bloc est trop large
                # ou trop haut. La condition d'arrêt porte uniquement sur la
                # hauteur réelle : même 4 lignes sont acceptées si elles
                # tiennent, mais aucune ligne ne peut atteindre wave_top.
                subtitle_font = font_obj
                seg_sub_pt = sub_pt
                lines: List[str] = []
                block_height = 0
                while True:
                    lines = _wrap_balanced(
                        words,
                        lambda t, f=subtitle_font: (
                            dummy_draw.textbbox((0, 0), t, font=f)[2]
                            - dummy_draw.textbbox((0, 0), t, font=f)[0]
                        ),
                        max_w,
                    )

                    line_heights = [
                        dummy_draw.textbbox((0, 0), line, font=subtitle_font)[3]
                        - dummy_draw.textbbox((0, 0), line, font=subtitle_font)[1]
                        for line in lines
                    ]
                    block_height = (
                        sum(line_heights)
                        + subtitle_line_gap * max(0, len(lines) - 1)
                        + subtitle_pad * 2
                    )
                    if block_height <= max_block_h:
                        break
                    # Le non-chevauchement est prioritaire sur la lisibilité :
                    # le plancher de confort peut être franchi sur un canevas
                    # exceptionnellement petit. On continue jusqu'à une taille
                    # réellement contenue, avec 1 pt comme borne terminale.
                    if seg_sub_pt <= subtitle_hard_floor:
                        logger.warning(
                            "VideoComposer: sous-titre sous le plancher de confort "
                            "(%dpt) pour rester au-dessus de la bande onde/logo",
                            subtitle_hard_floor,
                        )
                    next_pt = max(1, int(seg_sub_pt * 0.88))
                    if next_pt >= seg_sub_pt:
                        next_pt = seg_sub_pt - 1
                    seg_sub_pt = max(1, next_pt)
                    subtitle_font = _load_font(seg_sub_pt)

                line_heights = [
                    dummy_draw.textbbox((0, 0), line, font=subtitle_font)[3]
                    - dummy_draw.textbbox((0, 0), line, font=subtitle_font)[1]
                    for line in lines
                ]
                th = sum(line_heights) + subtitle_line_gap * (len(lines) - 1)
                pad_y = subtitle_pad
                bh = min(max_block_h, th + pad_y * 2)
                # Le calcul ci-dessus doit normalement suffire. Cette borne
                # défensive protège toutefois les très petits canevas contre
                # un arrondi de police : le bitmap ne dépasse jamais wave_top.
                if bh < th + 2:
                    pad_y = 1
                    bh = min(max_block_h, th + 2)

                # Rendu sur-échantillonné pour un texte net à toute résolution
                # (voir ``_supersample_factor``) : dessin à ``ss``× la taille,
                # puis réduction Lanczos avant de composer.
                render_w = width * ss
                draw_font = subtitle_font if ss == 1 else _load_font(seg_sub_pt * ss)
                img = Image.new('RGBA', (render_w, max(1, bh * ss)), (0, 0, 0, 0))
                draw = ImageDraw.Draw(img)

                y_l = pad_y * ss
                for line in lines:
                    bb = dummy_draw.textbbox((0, 0), line, font=draw_font)
                    tw = bb[2] - bb[0]
                    lh = bb[3] - bb[1]
                    draw.text(((render_w - tw) // 2, y_l), line, font=draw_font, fill=(*_hex_to_rgb(text_color), 255))
                    y_l += lh + subtitle_line_gap * ss

                if ss > 1:
                    img = img.resize((width, max(1, bh)), Image.LANCZOS)

                # Les sous-titres visibles suivent exactement la même timeline
                # TTS que le SRT, sans extension à la durée du fichier audio.
                if word_cursor >= len(timings):
                    logger.warning(
                        "VideoComposer: %d mot(s) du script sans timing TTS",
                        len(words),
                    )
                    continue

                first_word = word_cursor
                last_word = min(word_cursor + len(words) - 1, len(timings) - 1)
                start = _timing_value(timings[first_word], "offset_ms") / 1000.0
                end = (
                    _timing_value(timings[last_word], "offset_ms")
                    + _timing_value(timings[last_word], "duration_ms", 1000)
                ) / 1000.0
                word_cursor = last_word + 1

                # Créer le clip avec les bornes réelles du TTS.
                clip = ImageClip(np.array(img)).set_start(start).set_duration(max(0.05, end - start)).fx(fadein, 0.15).set_position((0, sub_y))
                text_clips.append(clip)
        else:
            # Fallback minimal si pas de segments
            logger.warning("VideoComposer: pas de segments de script, sous-titres vides")
            empty = ImageClip(np.zeros((height, width, 4), dtype=np.uint8), ismask=False)
            return CompositeVideoClip([empty], size=(width, height))

        # Ajout de l'onde sonore animée sous le sous-titre (#4DA3FF) - simplifié comme dans le script de référence
        try:
            # Calculer la durée totale
            if audio_duration_ms and audio_duration_ms > 0:
                total_dur = audio_duration_ms / 1000.0
            elif timings:
                try:
                    last_t = timings[-1]
                    last_offset = getattr(last_t, "offset_ms", 0) if hasattr(last_t, "offset_ms") else last_t.get("offset_ms", 0) if isinstance(last_t, dict) else 0
                    last_dur = getattr(last_t, "duration_ms", 1000) if hasattr(last_t, "duration_ms") else last_t.get("duration_ms", 1000) if isinstance(last_t, dict) else 1000
                    total_dur = (last_offset + last_dur) / 1000.0
                except Exception:
                    total_dur = 10.0
            else:
                total_dur = 10.0

            wave_geometry = self._wave_geometry(width, height, platform)
            wave_x = wave_geometry["x"]
            wave_w = wave_geometry["width"]
            wave_h = wave_geometry["height"]
            # L'onde et le logo sont centrés sur la même ligne dans la bande
            # commune. Le logo est ancré à droite par _build_branding_overlay_ex.
            wave_y = wave_geometry["y"]

            # Utiliser un FPS réduit pour l'animation (10 FPS suffit pour onde sonore)
            wave_fps = 10  # Animation simple, pas besoin de plus
            frames_rgb = []
            mask_frames = []
            n_bars = 32
            bar_spacing = wave_w / n_bars
            bar_w = bar_spacing * 0.55

            import math
            from moviepy.editor import ImageSequenceClip, VideoClip, vfx

            for fi in range(wave_fps):
                t = fi / wave_fps
                img = Image.new('RGBA', (wave_w, wave_h), (0, 0, 0, 0))
                draw = ImageDraw.Draw(img)
                for i in range(n_bars):
                    p1 = math.sin(t * 12.0 + i * 0.45)
                    p2 = math.cos(t * 18.0 - i * 0.3)
                    p3 = math.sin(t * 8.0 + i * 0.75)
                    amp = 0.15 + 0.85 * abs((p1 + p2 + p3) / 3.0)

                    bar_h = max(6, int(wave_h * amp))
                    x0 = int(i * bar_spacing + (bar_spacing - bar_w) / 2)
                    x1 = int(x0 + bar_w)
                    y0 = (wave_h - bar_h) // 2
                    y1 = y0 + bar_h
                    alpha = int(180 + 75 * amp)
                    draw.rounded_rectangle([(x0, y0), (x1, y1)], radius=3, fill=(77, 163, 255, alpha))

                arr = np.array(img)
                frames_rgb.append(arr[:, :, :3])
                mask_frames.append((arr[:, :, 3] / 255.0).astype(np.float64))

            clip_rgb = ImageSequenceClip(frames_rgb, fps=wave_fps).fx(vfx.loop, duration=total_dur)
            mask_clip = VideoClip(lambda t: mask_frames[int((t * wave_fps) % wave_fps)], ismask=True, duration=total_dur)
            wave_clip = clip_rgb.set_mask(mask_clip).set_position((wave_x, wave_y))
            text_clips.append(wave_clip)
        except Exception as exc_wave:
            logger.warning("VideoComposer: impossible de créer l'onde sonore animée: %s", exc_wave)

        if not text_clips:
            empty = ImageClip(
                np.zeros((height, width, 4), dtype=np.uint8), ismask=False
            )
            return CompositeVideoClip([empty], size=(width, height))

        return CompositeVideoClip(text_clips, size=(width, height))

    # ------------------------------------------------------------------
    # compose — méthode principale
    # ------------------------------------------------------------------

    @staticmethod
    def _storage_key_from_url(audio_url: str, storage_service: "StorageService") -> str:
        """Convertit une URL de stockage en clé d'objet.

        ``StorageService.get_object_url`` peut retourner soit une URL API
        (`/files/download?object_name=...`), soit une URL présignée MinIO.
        Dans le second cas, l'URL contient généralement le bucket dans son
        chemin (`/videos/pipeline/...`) et ses paramètres X-Amz ne font pas
        partie de la clé objet.
        """
        parsed_url = urllib.parse.urlparse(audio_url)
        query = urllib.parse.parse_qs(parsed_url.query)

        object_name = query.get("object_name", [None])[0]
        if object_name:
            return urllib.parse.unquote(object_name)

        # Une URL présignée S3/MinIO est identifiée par ses paramètres de
        # signature. On accepte aussi une URL HTTP de stockage sans signature
        # afin de rester compatible avec les URLs retournées en développement.
        if parsed_url.scheme in {"http", "https"} and parsed_url.netloc:
            path = urllib.parse.unquote(parsed_url.path).lstrip("/")
            bucket_name = getattr(storage_service, "bucket_name", None)
            if bucket_name and path == bucket_name:
                return ""
            if bucket_name and path.startswith(f"{bucket_name}/"):
                return path[len(bucket_name) + 1 :]
            return path

        return audio_url

    def compose(
        self,
        params: "VideoCompositionParams",
        batch_id: str,
        row_id: str,
        storage_service: "StorageService",
    ) -> str:
        """
        Orchestre la composition complète :

        1. Résolution selon la plateforme cible
        2. Couche 1 — fond (image ou dégradé)
        3. Couche 2 — branding (voile + logo)
        4. Couche 3 — texte animé synchronisé
        5. Assemblage CompositeVideoClip
        6. Téléchargement de l'audio et attachement
        7. Fixation de la durée sur la durée audio
        8. Export MP4 vers fichier temporaire
        9. Upload MinIO à pipeline/batches/{batch_id}/{row_id}/video.mp4
        10. Nettoyage des fichiers temporaires
        11. Retour de l'URL MinIO

        Raises:
            RuntimeError: en cas d'erreur à n'importe quelle étape.
        """
        if not _MOVIEPY_AVAILABLE:
            raise ImportError(_MP_IMPORT_ERROR)

        tmp_audio_path: Optional[str] = None
        tmp_video_path: Optional[str] = None

        try:
            import httpx
            import numpy as np
            import os

            # 1 — Résolution selon la plateforme cible + mode de qualité
            # CORRECTION : Utiliser le format approprié selon la plateforme
            format_config = self.PLATFORM_FORMATS.get(
                params.plateforme_cible,
                self.DEFAULT_FORMAT
            )
            
            # Déterminer le mode de qualité.
            # Priorité : choix utilisateur (params.quality_mode) > .env > "test".
            quality_mode, quality_source = _resolve_quality_mode(
                params.quality_mode,
                self.QUALITY_MODES,
                os.getenv("VIDEO_QUALITY_MODE"),
            )

            quality_config = self.QUALITY_MODES[quality_mode]
            
            # Calculer dimensions finales selon le mode qualité
            base_width = format_config["width"]
            base_height = format_config["height"]
            scale = quality_config["scale"]
            
            width = int(base_width * scale)
            height = int(base_height * scale)
            fps = quality_config["fps"]
            
            logger.info(
                "VideoComposer: composition %s×%s (%s) @ %dfps [mode=%s, scale=%.0f%%] pour %s — batch=%s row=%s",
                width, height, format_config["ratio"], fps, quality_mode, scale * 100,
                params.plateforme_cible, batch_id, row_id,
            )

            # 2 — Fond
            background = self._build_background(
                width=width,
                height=height,
                background_image_url=params.background_image_url,
                primary_color=params.primary_color,
                secondary_color=params.secondary_color,
                background_color=(params.branding_data or {}).get("background_color", "#ffffff"),
            )

            # 3 — Branding overlay (retourne aussi le bas réel de l'en-tête)
            branding, header_bottom = self._build_branding_overlay_ex(
                width=width,
                height=height,
                logo_url=params.logo_url,
                title=params.title,
                branding_data=params.branding_data,
                platform=params.plateforme_cible,
                quality_scale=scale,
                # CORRECTION : ne plus passer legende
            )

            # 4 — Police
            font_path_obj = get_font_path("Roboto-Regular.ttf")
            font_path: Optional[str] = str(font_path_obj) if font_path_obj else None

            # 5 — Couche texte
            # Construire les segments à partir des timings (un mot par timing)
            # On regroupe par blocs de 5 mots maximum pour une lisibilité correcte
            script_segments = _build_script_segments(params.script, params.timings)
            text_layer = self._build_text_layer(
                width=width,
                height=height,
                script_segments=script_segments,
                timings=params.timings,
                font_path=font_path,
                text_color=(params.branding_data or {}).get("text_color", "#000000"),
                audio_duration_ms=params.audio_duration_ms,
                header_bottom=header_bottom,
                platform=params.plateforme_cible,
                quality_scale=scale,
            )

            # 6 — Audio : lecture directe depuis le stockage (MySQL ou MinIO) sans HTTP
            audio_url = params.audio_url
            logger.info("VideoComposer: lecture audio depuis %s", audio_url)
            fd_audio, tmp_audio_path = tempfile.mkstemp(suffix=".mp3")
            try:
                # Extraire la clé objet depuis l'URL (API ou URL présignée
                # MinIO) : les paramètres X-Amz ne sont jamais une clé objet.
                audio_key = self._storage_key_from_url(audio_url, storage_service)

                audio_bytes = storage_service.get_object_bytes(audio_key)
                if not audio_bytes and "/storage/" in audio_key:
                    rel_key = audio_key.split("/storage/", 1)[1]
                    audio_bytes = storage_service.get_object_bytes(rel_key)
                if not audio_bytes and "/pipeline/" in audio_key:
                    rel_key = "pipeline/" + audio_key.split("/pipeline/", 1)[1]
                    audio_bytes = storage_service.get_object_bytes(rel_key)

                if not audio_bytes:
                    raise RuntimeError(f"Impossible de lire l'audio depuis le stockage : {audio_key}")

                with os.fdopen(fd_audio, "wb") as f:
                    f.write(audio_bytes)
            except Exception:
                try:
                    os.close(fd_audio)
                except Exception:
                    pass
                raise

            audio_clip = AudioFileClip(tmp_audio_path)
            audio_duration = audio_clip.duration  # secondes

            # 7 — Fixation de la durée sur les clips statiques
            background = background.set_duration(audio_duration)
            branding = branding.set_duration(audio_duration)
            text_layer = text_layer.set_duration(audio_duration)

            # 8 — Assemblage
            video = CompositeVideoClip(
                [background, branding, text_layer],
                size=(width, height),
            )
            video = video.set_audio(audio_clip)
            video = video.set_duration(audio_duration)

            # 9 — Export MP4 vers fichier temporaire
            _, tmp_video_path = tempfile.mkstemp(suffix=".mp4")
            logger.info("VideoComposer: export MP4 → %s", tmp_video_path)
            
            # Utiliser les paramètres du mode qualité
            video.write_videofile(
                tmp_video_path,
                codec="libx264",
                audio_codec="aac",
                fps=fps,  # Utiliser FPS du mode qualité
                preset=quality_config["preset"],
                bitrate=quality_config["bitrate"],
                threads=4,
                logger=None,
            )

            # 10 — Upload MinIO
            object_key = f"pipeline/batches/{batch_id}/{row_id}/video.mp4"
            with open(tmp_video_path, "rb") as f:
                video_bytes = f.read()

            logger.info(
                "VideoComposer: upload MinIO → %s (%d bytes)", object_key, len(video_bytes)
            )
            storage_service.put_object(
                object_name=object_key,
                data=video_bytes,
                content_type="video/mp4",
            )

            video_url = storage_service.get_object_url(object_key) or object_key
            logger.info("VideoComposer: vidéo disponible à %s", video_url)
            return video_url

        except Exception as exc:
            logger.exception(
                "VideoComposer: erreur lors de la composition — batch=%s row=%s : %s",
                batch_id, row_id, exc,
            )
            raise RuntimeError(
                f"VideoComposer.compose a échoué pour batch={batch_id} row={row_id}: {exc}"
            ) from exc

        finally:
            # 11 — Nettoyage des fichiers temporaires
            for path in (tmp_audio_path, tmp_video_path):
                if path and os.path.exists(path):
                    try:
                        os.remove(path)
                    except OSError as cleanup_err:
                        logger.warning(
                            "VideoComposer: impossible de supprimer le fichier temp %s — %s",
                            path, cleanup_err,
                        )


# ---------------------------------------------------------------------------
# Helper — construction des segments de script à partir des timings
# ---------------------------------------------------------------------------


def _build_script_segments(
    script: str,
    timings: List[Any],
    words_per_segment: int = 5,
) -> List[str]:
    """Construit les blocs visibles à partir des mots réellement synthétisés.

    Edge TTS peut produire une segmentation différente de ``str.split()``
    (ponctuation, apostrophes, nombres, etc.). Le texte affiché doit donc être
    construit avec ``WordTiming.word``, comme le SRT. Ainsi, chaque mot affiché
    correspond exactement à un timing consommé par ``_build_text_layer``.

    ``script`` reste dans la signature pour conserver l'API existante et pour
    documenter le script source envoyé au TTS. Il ne sert volontairement pas à
    reconstruire les sous-titres lorsque des timings sont disponibles.
    """
    if not timings:
        # Sans timings TTS, aucun texte ne peut être synchronisé de manière
        # fiable. Le fallback conserve toutefois le comportement utile des
        # compositions/tests qui ne fournissent pas encore de TTS.
        if not script:
            return []
        words = script.split()
    else:
        words = []
        for timing in timings:
            word = (
                timing.get("word")
                if isinstance(timing, dict)
                else getattr(timing, "word", None)
            )
            if word is not None and str(word).strip():
                words.append(str(word).strip())

        if not words:
            logger.warning(
                "VideoComposer: timings TTS présents mais aucun mot exploitable"
            )
            return []

    if words_per_segment <= 0:
        raise ValueError("words_per_segment doit être strictement positif")

    return [
        " ".join(words[i:i + words_per_segment])
        for i in range(0, len(words), words_per_segment)
    ]
