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

# Contrainte technique imposée par TikTok : la plus petite dimension du média
# doit atteindre 720 px (sinon ``picture_size_check_failed``). Comme pour le FPS,
# réduire la résolution pour accélérer un rendu ne doit jamais produire un fichier
# que la plateforme refusera. La contrainte est exprimée en plus petite dimension
# afin de rester valable pour toute orientation (portrait, carré, paysage).
TIKTOK_MIN_SHORT_SIDE = int(os.getenv("TIKTOK_MIN_SHORT_SIDE", "720"))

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


def _resolve_export_fps(
    platform: str,
    format_config: dict[str, Any],
    quality_config: dict[str, Any],
) -> int:
    """Retourne la cadence d'export sans laisser la qualité invalider TikTok."""
    if str(platform or "").strip().lower() == "tiktok":
        return int(format_config["fps"])
    return int(quality_config["fps"])


def _resolve_export_dimensions(
    platform: str,
    format_config: dict[str, Any],
    quality_config: dict[str, Any],
) -> tuple[int, int]:
    """Retourne les dimensions d'export sans produire un média refusé par la cible.

    La qualité pilote l'échelle du rendu (le mode ``test`` rend volontairement
    petit pour accélérer la vérification du pipeline). TikTok impose en revanche
    un minimum de 720 px sur la plus petite dimension : une vidéo 270×480
    (mode ``test``) est rejetée côté plateforme après l'appel Zernio, ce qui fait
    échouer toute la ligne alors que le rendu est correct. On ne descend donc
    jamais sous ce seuil pour TikTok, et on conserve le ratio de la plateforme.
    """
    base_width = int(format_config["width"])
    base_height = int(format_config["height"])
    scale = float(quality_config["scale"])

    width = max(1, int(base_width * scale))
    height = max(1, int(base_height * scale))

    if str(platform or "").strip().lower() != "tiktok":
        return width, height

    shortest = min(width, height)
    if shortest < TIKTOK_MIN_SHORT_SIDE:
        # Remonter proportionnellement : les deux dimensions sont arrondies au
        # pixel pair supérieur, requis par l'encodeur H.264 en 4:2:0.
        ratio = TIKTOK_MIN_SHORT_SIDE / shortest
        width = int(base_width * scale * ratio)
        height = int(base_height * scale * ratio)

    if width % 2:
        width += 1
    if height % 2:
        height += 1
    return width, height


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
    # Zones strictement disjointes, exprimées en ratios de la hauteur du canevas.
    # Les profils portrait/carré/paysage correspondent respectivement à TikTok,
    # Facebook et LinkedIn/YouTube.
    LAYOUT_ZONES: dict[str, dict[str, float]] = {
        "portrait": {
            # TikTok 9:16 : la zone de marque est volontairement plus haute
            # afin de conserver une taille de texte réellement lisible. Les
            # zones restent contiguës et la réserve basse protège l'interface
            # TikTok.
            "logo_top": 0.03, "logo_bottom": 0.15,
            "title_top": 0.15, "title_bottom": 0.30,
            "info_top": 0.30, "info_bottom": 0.52,
            "subtitle_top": 0.52, "subtitle_bottom": 0.72,
            "wave_top": 0.72, "wave_bottom": 0.84,
            "footer_top": 0.85, "footer_bottom": 0.92,
        },
        "square": {
            "logo_top": 0.00, "logo_bottom": 0.18,
            "title_top": 0.18, "title_bottom": 0.38,
            "info_top": 0.38, "info_bottom": 0.55,
            "subtitle_top": 0.55, "subtitle_bottom": 0.82,
            "wave_top": 0.82, "wave_bottom": 1.00,
            "footer_top": 1.00, "footer_bottom": 1.00,
        },
        "landscape": {
            "logo_top": 0.00, "logo_bottom": 0.20,
            "title_top": 0.20, "title_bottom": 0.40,
            "info_top": 0.40, "info_bottom": 0.58,
            "subtitle_top": 0.58, "subtitle_bottom": 0.80,
            "wave_top": 0.80, "wave_bottom": 1.00,
            "footer_top": 1.00, "footer_bottom": 1.00,
        },
    }

    # Plafond de sécurité du nombre de lignes de coordonnées. Il est
    # volontairement élevé : le bloc entreprise est dimensionné par
    # « shrink-to-fit » dans sa bande mesurée, l'abréviation avec ellipsis ne
    # devant intervenir qu'en tout dernier recours.
    MAX_INFO_LINES = 4

    MAX_INFO_LINES_BY_PROFILE: dict[str, int] = {
        "portrait": 3,
        "square": 12,
        "landscape": 12,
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
        """Retourne le profil carré, portrait ou paysage.

        YouTube et LinkedIn utilisent volontairement le même layout 16:9.
        """
        return cls._layout_profile(width, height)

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
        """Calcule une onde centrée dans la zone basse du format."""
        zones = cls.LAYOUT_ZONES[cls._zones_profile(width, height, platform)]
        profile = cls._zones_profile(width, height, platform)
        is_youtube = bool(platform) and str(platform).strip().lower() == "youtube"
        # TikTok reste inchangé. YouTube utilise une onde plus resserrée et
        # plus dense, sans modifier la géométrie LinkedIn/paysage générique.
        wave_width_ratio = (
            0.70 if profile == "portrait" else
            0.46 if is_youtube else 0.66
        )
        wave_height_ratio = 0.050 if profile == "portrait" else 0.045
        wave_width = max(1, int(width * wave_width_ratio))
        wave_height = max(1, int(height * wave_height_ratio))
        band_top = int(height * zones["wave_top"])
        band_bottom = int(height * zones["wave_bottom"])
        center_y = (band_top + band_bottom) // 2
        wave_x = max(0, (width - wave_width) // 2)
        return {
            "x": wave_x,
            "y": max(0, center_y - wave_height // 2),
            "width": wave_width,
            "height": wave_height,
            "area_left": 0,
            "area_right": width,
            "gap": 0,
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
                    # Image plus large — recadrer horizontalement.
                    # On scale d'abord sur la hauteur pour garantir une couverture
                    # complète, puis on centre le recadrage horizontal.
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
    ) -> tuple["CompositeVideoClip", int]:
        """Construit le branding dans des zones verticales indépendantes."""
        if not _MOVIEPY_AVAILABLE:
            raise ImportError(_MP_IMPORT_ERROR)

        import numpy as np
        from PIL import Image, ImageDraw, ImageFont

        branding = branding_data or {}
        profile = self._zones_profile(width, height, platform)
        zones = self.LAYOUT_ZONES[profile]
        text_rgb = _hex_to_rgb(branding.get("text_color", "#ffffff"))
        ss = _supersample_factor(quality_scale)
        font_path = str(
            get_font_path("Roboto-Bold.ttf")
            or "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        )

        def load_font(size: float):
            try:
                return ImageFont.truetype(font_path, max(1, int(round(size))))
            except Exception:
                return ImageFont.load_default()

        dummy = ImageDraw.Draw(Image.new("RGBA", (1, 1)))

        def measure(text: str, font) -> tuple[int, int]:
            box = dummy.textbbox((0, 0), text, font=font)
            return box[2] - box[0], box[3] - box[1]

        normalized_platform = str(platform or "").strip().lower()
        is_youtube = normalized_platform == "youtube"
        is_facebook = normalized_platform == "facebook"

        def render_zone(
            text: str,
            top_key: str,
            bottom_key: str,
            ratio: float,
            max_lines: int,
            align_top: bool = False,
        ):
            text = str(text or "").strip()
            if not text:
                return None
            top = int(height * zones[top_key])
            bottom = int(height * zones[bottom_key])
            zone_h = max(1, bottom - top)
            max_w = max(1, int(width * 0.88))

            def wrap_preserving_lines(value: str, font) -> list[str]:
                """Retourne les lignes sans mélanger les champs de branding."""
                result: list[str] = []
                for paragraph in value.upper().splitlines():
                    words = paragraph.split()
                    if words:
                        result.extend(
                            _wrap_balanced(words, lambda t: measure(t, font)[0], max_w)
                        )
                return result

            pt = max(2, int(min(width * ratio, zone_h * 0.34)))
            while pt > 1:
                font = load_font(pt)
                lines = wrap_preserving_lines(text, font)
                heights = [measure(line, font)[1] for line in lines]
                gap = max(1, int(pt * 0.12))
                content_h = sum(heights) + gap * max(0, len(lines) - 1)
                if len(lines) <= max_lines and content_h <= zone_h * 0.86:
                    break
                pt -= 1
            font = load_font(pt)
            lines = wrap_preserving_lines(text, font)
            gap = max(1, int(pt * 0.12))
            render_w, render_h = width * ss, max(1, zone_h * ss)
            image = Image.new("RGBA", (render_w, render_h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(image)
            draw_font = load_font(pt * ss)
            heights = [measure(line, draw_font)[1] for line in lines]
            content_height = sum(heights) + gap * ss * max(0, len(lines) - 1)
            y = max(0, (render_h - content_height) // 2)
            if align_top:
                # YouTube conserve son espace actuel ; Facebook utilise
                # maintenant 7 % de la hauteur de la vidéo.
                top_offset = 0.02 if is_youtube else 0.07 if is_facebook else 0.0
                y = max(0, int(height * top_offset * ss))
            for line, line_h in zip(lines, heights):
                line_w, _ = measure(line, draw_font)
                draw.text(((render_w - line_w) // 2, y), line, font=draw_font, fill=(*text_rgb, 255))
                y += line_h + gap * ss
            if ss > 1:
                image = image.resize((width, zone_h), Image.LANCZOS)
            return ImageClip(np.array(image), ismask=False).set_position((0, top))

        veil = np.zeros((height, width, 4), dtype=np.uint8)
        veil[:, :, 3] = 120
        clips = [ImageClip(veil, ismask=False)]

        # Le titre TikTok est volontairement deux fois plus grand que dans
        # les autres formats. Le moteur conserve toutefois l'ajustement
        # automatique si le texte ne tient pas dans la zone portrait.
        title_ratio = 0.090 if profile == "portrait" else 0.045
        title_clip = render_zone(
            title or "CAMERFLOW VIDEO",
            "title_top",
            "title_bottom",
            title_ratio,
            3,
            align_top=is_youtube or is_facebook,
        )
        if title_clip is not None:
            clips.append(title_clip)

        info_values = {
            key: str(branding.get(key)).strip()
            for key in (
                "company_name", "tagline", "website", "email", "phone",
                "secondary_phone", "address",
            )
            if branding.get(key) and str(branding.get(key)).strip()
        }
        if profile == "portrait" or is_facebook:
            # TikTok et Facebook utilisent une information par ligne pour
            # préserver la lisibilité : les numéros et l'adresse sont séparés.
            info_lines = [
                info_values.get("company_name", ""),
                info_values.get("tagline", ""),
                info_values.get("website", ""),
                info_values.get("email", ""),
                " — ".join(value for key, value in (
                    ("phone", info_values.get("phone")),
                    ("secondary_phone", info_values.get("secondary_phone")),
                ) if value),
                info_values.get("address", ""),
            ]
            info_max_lines = 6
        else:
            info_lines = [
                " — ".join(value for key, value in (
                    ("company_name", info_values.get("company_name")),
                    ("tagline", info_values.get("tagline")),
                ) if value),
                " — ".join(value for key, value in (
                    ("website", info_values.get("website")),
                    ("email", info_values.get("email")),
                ) if value),
                " — ".join(value for key, value in (
                    ("phone", info_values.get("phone")),
                    ("secondary_phone", info_values.get("secondary_phone")),
                    ("address", info_values.get("address")),
                ) if value),
            ]
            info_max_lines = self._max_info_lines(profile)
        info_text = "\n".join(line for line in info_lines if line)
        # Six lignes permettent d'augmenter fortement la lisibilité du
        # branding portrait sans créer de longue ligne écrasée.
        info_ratio = 0.065 if profile == "portrait" else 0.045 if is_facebook else 0.020
        info_clip = render_zone(info_text, "info_top", "info_bottom", info_ratio, info_max_lines)
        if info_clip is not None:
            clips.append(info_clip)

        if profile == "portrait" and branding.get("website"):
            footer_clip = render_zone(branding["website"], "footer_top", "footer_bottom", 0.026, 1)
            if footer_clip is not None:
                clips.append(footer_clip)

        if logo_url:
            try:
                import httpx
                from io import BytesIO
                with httpx.Client(follow_redirects=True, timeout=30.0) as client:
                    response = client.get(logo_url)
                    response.raise_for_status()
                logo = Image.open(BytesIO(response.content)).convert("RGBA")
                zone_top = int(height * zones["logo_top"])
                zone_bottom = int(height * zones["logo_bottom"])
                zone_h = max(1, zone_bottom - zone_top)
                normalized_platform = str(platform or "").strip().lower()
                is_youtube = normalized_platform == "youtube"
                is_facebook = normalized_platform == "facebook"
                # YouTube conserve son agrandissement actuel. Facebook reçoit
                # une taille 1,5× supérieure à la taille standard, avec une
                # largeur plafonnée pour éviter tout débordement horizontal.
                if is_youtube:
                    logo_width_ratio = 1.20  # 0,96 × 1,25
                    max_logo_height = int(zone_h * 0.95 * 1.25)
                    target_w = max(1, int(width * logo_width_ratio))
                    target_w = min(target_w, max(1, int(width * 0.99)))
                    target_h = max(1, int(logo.height * target_w / max(1, logo.width)))
                    if target_h > max_logo_height:
                        target_h = max(1, max_logo_height)
                        target_w = max(1, int(logo.width * target_h / max(1, logo.height)))
                elif is_facebook:
                    logo_width_ratio = 0.78 * 1.5
                    max_logo_height = int(zone_h * 0.95 * 1.5)
                    target_w = min(
                        max(1, int(width * logo_width_ratio)),
                        max(1, int(width * 0.99)),
                        max(1, logo.width),
                    )
                    target_h = max(1, int(logo.height * target_w / max(1, logo.width)))
                    if target_h > max_logo_height:
                        target_h = max(1, max_logo_height)
                        target_w = max(1, int(logo.width * target_h / max(1, logo.height)))
                else:
                    target_w = min(int(width * 0.78), max(1, logo.width))
                    target_h = max(1, int(logo.height * target_w / max(1, logo.width)))
                    if target_h > int(zone_h * 0.95):
                        target_h = max(1, int(zone_h * 0.95))
                        target_w = max(1, int(logo.width * target_h / max(1, logo.height)))
                logo = logo.resize((target_w, target_h), Image.LANCZOS)
                logo_y = (
                    zone_bottom - target_h
                    if is_youtube or is_facebook
                    else zone_top + (zone_h - target_h) // 2
                )
                clips.append(ImageClip(np.array(logo), ismask=False).set_position(
                    ((width - target_w) // 2, max(zone_top, logo_y))
                ))
            except Exception as exc:
                logger.warning("VideoComposer: impossible de charger le logo (%s).", exc)

        return CompositeVideoClip(clips, size=(width, height)), int(height * zones["info_bottom"])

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

    @staticmethod
    def _analyze_audio_fft(
        audio_clip: Any,
        duration: float,
        n_bars: int,
        fps: int,
        sample_rate: int = 8000,
    ) -> Optional[list[list[float]]]:
        """Retourne une matrice temps × bandes issue du signal audio réel.

        MoviePy fournit déjà la lecture décodée de l'audio. On l'utilise donc
        pour éviter d'ajouter SciPy comme dépendance : chaque fenêtre temporelle
        est transformée en spectre par ``numpy.fft.rfft``, puis regroupée en
        bandes logarithmiques adaptées à la voix humaine. La normalisation par
        percentile rend le résultat lisible sans amplifier excessivement les
        silences ou les quelques pics d'un fichier.
        """
        try:
            import numpy as np

            if duration <= 0 or n_bars <= 0 or fps <= 0:
                return None

            # ``to_soundarray`` appelle ``numpy.vstack`` dans certaines
            # versions de MoviePy et échoue avec les clips MP3 longs. Le
            # décodage par morceaux évite cet empilement interne.
            chunks = []
            for chunk in audio_clip.iter_chunks(
                chunk_duration=0.5,
                fps=sample_rate,
                quantize=False,
                nbytes=2,
                logger=None,
            ):
                chunk_array = np.asarray(chunk, dtype=np.float32)
                if chunk_array.size:
                    chunks.append(chunk_array)
            if not chunks:
                return None
            samples = np.concatenate(chunks, axis=0)
            if samples.ndim == 2:
                samples = samples.mean(axis=1)
            samples = samples.reshape(-1)
            samples = samples - float(np.mean(samples))

            frame_count = max(1, int(np.ceil(duration * fps)))
            window_size = max(256, int(sample_rate * 0.08))
            # Une fenêtre fixe avec recouvrement donne une animation stable,
            # même lorsque la durée audio n'est pas un multiple de la fenêtre.
            window = np.hanning(window_size).astype(np.float32)
            spectrum_size = window_size // 2 + 1
            frequencies = np.fft.rfftfreq(window_size, 1.0 / sample_rate)
            low_hz = 70.0
            high_hz = min(sample_rate / 2.0, 4000.0)
            edges = np.geomspace(low_hz, high_hz, n_bars + 1)
            band_indices = [
                np.where((frequencies >= edges[i]) & (frequencies < edges[i + 1]))[0]
                for i in range(n_bars)
            ]

            raw_frames: list[np.ndarray] = []
            energy_frames: list[float] = []
            for frame_index in range(frame_count):
                center = int((frame_index + 0.5) * sample_rate / fps)
                start = center - window_size // 2
                end = start + window_size
                chunk = np.zeros(window_size, dtype=np.float32)
                source_start = max(0, start)
                source_end = min(len(samples), end)
                if source_end > source_start:
                    chunk[source_start - start:source_end - start] = samples[source_start:source_end]
                windowed_chunk = chunk * window
                energy_frames.append(float(np.sqrt(np.mean(windowed_chunk ** 2))))
                magnitudes = np.abs(np.fft.rfft(windowed_chunk)) / max(1, window_size)
                bands = np.array(
                    [float(np.sqrt(np.mean(magnitudes[idx] ** 2))) if idx.size else 0.0
                     for idx in band_indices],
                    dtype=np.float32,
                )
                raw_frames.append(bands)

            if not raw_frames:
                return None
            # Tableau préalloué : évite les différences de comportement entre
            # versions NumPy lors de l'empilement de séquences de tableaux.
            matrix = np.zeros((len(raw_frames), n_bars), dtype=np.float32)
            for row_index, frame_bands in enumerate(raw_frames):
                matrix[row_index, :min(n_bars, len(frame_bands))] = frame_bands[:n_bars]
            reference = float(np.percentile(matrix, 95)) if matrix.size else 0.0
            energy = np.asarray(energy_frames, dtype=np.float32)
            energy_reference = float(np.percentile(energy, 95)) if energy.size else 0.0
            if reference <= 1e-8 or energy_reference <= 1e-8:
                return None
            # L'enveloppe RMS globale rend les attaques vocales visibles dans
            # toute la largeur, tandis que les bandes FFT conservent le détail
            # fréquentiel de chaque instant.
            energy = np.clip(energy / energy_reference, 0.0, 1.0)
            matrix = matrix * (0.25 + 0.75 * energy[:, None])
            # Compression logarithmique : les amplitudes vocales ont une très
            # grande dynamique. Sans cette étape, quelques pics dominent tout
            # le spectre et les frames paraissent presque immobiles.
            matrix = np.log1p(matrix / reference * 40.0) / np.log1p(40.0)
            matrix = np.clip(matrix, 0.0, 1.0)
            # Conserver un filet central visible, tout en gardant les écarts
            # temporels réels entre les passages parlés et les silences.
            matrix = np.maximum(matrix, 0.015)
            return matrix.tolist()
        except Exception as exc:
            logger.warning("VideoComposer: analyse FFT indisponible: %s", exc)
            return None

    def _build_text_layer(
        self,
        width: int,
        height: int,
        script_segments: List[str],
        timings: List[Any],
        font_path: Optional[str],
        text_color: str = "#ffffff",
        audio_duration_ms: Optional[int] = None,
        header_bottom: Optional[int] = None,
        platform: Optional[str] = None,
        quality_scale: float = 1.0,
        waveform_data: Optional[list[list[float]]] = None,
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
        # La zone 4 est autonome : le branding est désormais réparti dans les
        # zones 1 à 3 et le pied de page éventuel dans la zone 6. La valeur
        # historique ``header_bottom`` reste acceptée dans la signature pour
        # compatibilité, mais ne peut plus déplacer les sous-titres.
        anchor_y = subtitle_zone_top
        max_block_h = max(1, subtitle_zone_bottom - subtitle_zone_top)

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

            profile = self._zones_profile(width, height, platform)
            wave_geometry = self._wave_geometry(width, height, platform)
            wave_x = wave_geometry["x"]
            wave_w = wave_geometry["width"]
            wave_h = wave_geometry["height"]
            # L'onde et le logo sont centrés sur la même ligne dans la bande
            # commune. Le logo est ancré à droite par _build_branding_overlay_ex.
            wave_y = wave_geometry["y"]

            # Animation légère : chaque frame lit les amplitudes des bandes FFT
            # correspondant à son instant audio. Sans données exploitables, le
            # rendu reste visible avec une silhouette statique de repli.
            wave_fps = 12
            frames_rgb = []
            mask_frames = []
            is_youtube = bool(platform) and str(platform).strip().lower() == "youtube"
            n_bars = 96 if profile == "portrait" else (96 if is_youtube else 88)
            bar_spacing = wave_w / n_bars

            from moviepy.editor import ImageSequenceClip, VideoClip, vfx

            fft_frames = waveform_data or [[0.32] * n_bars]
            for fi in range(max(1, int((total_dur * wave_fps) + 0.999))):
                frame_values = fft_frames[min(len(fft_frames) - 1, int(fi * len(fft_frames) / max(1, int(total_dur * wave_fps))))]
                img = Image.new('RGBA', (wave_w, wave_h), (0, 0, 0, 0))
                draw = ImageDraw.Draw(img)
                center_y = wave_h // 2

                # Ligne centrale ponctuelle, comme sur la référence visuelle.
                # Elle reste visible même dans les passages silencieux.
                dot_step = max(3, int(bar_spacing * 0.52))
                dot_radius = max(1, int(round(wave_h * 0.012)))
                for dot_x in range(dot_radius, wave_w, dot_step):
                    draw.ellipse(
                        [
                            (dot_x - dot_radius, center_y - dot_radius),
                            (dot_x + dot_radius, center_y + dot_radius),
                        ],
                        fill=(77, 163, 255, 190),
                    )

                for i in range(n_bars):
                    raw_amp = float(frame_values[i]) if i < len(frame_values) else 0.32
                    raw_amp = max(0.0, min(1.0, raw_amp))
                    # Extrémités plus discrètes, centre plus présent.
                    edge = min(1.0, (i + 1) / 6.0, (n_bars - i) / 6.0)
                    # Accentuer légèrement le contraste entre les attaques
                    # vocales et les passages faibles après compression FFT.
                    amp = 0.06 + 0.94 * (raw_amp ** 0.78) * (0.55 + 0.45 * edge)

                    # Traits fins et symétriques autour de la ligne centrale.
                    # Le léger décalage en x donne une densité proche de la
                    # référence sans transformer l'onde en histogramme.
                    bar_h = max(2, int((wave_h * 0.47) * amp))
                    x_center = int(i * bar_spacing + bar_spacing / 2)
                    line_w = 1
                    x0 = max(0, x_center - line_w // 2)
                    x1 = min(wave_w - 1, x0 + line_w)
                    y0 = max(0, center_y - bar_h)
                    y1 = min(wave_h - 1, center_y + bar_h)
                    alpha = int(180 + 75 * amp)
                    draw.line(
                        [(x_center, y0), (x_center, y1)],
                        fill=(77, 163, 255, alpha),
                        width=line_w,
                    )
                    # Point lumineux au centre de chaque trait pour renforcer
                    # l'aspect audio-technique de la référence.
                    draw.ellipse(
                        [
                            (x0, center_y - 1),
                            (x1 + 1, center_y + 1),
                        ],
                        fill=(110, 190, 255, min(255, alpha + 20)),
                    )

                arr = np.array(img)
                frames_rgb.append(arr[:, :, :3])
                mask_frames.append((arr[:, :, 3] / 255.0).astype(np.float64))

            frame_total = len(frames_rgb)

            def _frame_index(t: float) -> int:
                # Clamp plutôt que modulo : l'onde suit toute la timeline audio
                # et reste sur la dernière frame pendant l'ultime intervalle.
                return min(frame_total - 1, max(0, int(float(t) * wave_fps)))

            # Rendu dynamique explicite. Cette approche évite que
            # ImageSequenceClip.fx(loop) et le masque aient deux timelines
            # différentes, ce qui pouvait donner une onde visuellement figée.
            clip_rgb = VideoClip(
                lambda t: frames_rgb[_frame_index(t)],
                duration=total_dur,
            )
            mask_clip = VideoClip(
                lambda t: mask_frames[_frame_index(t)],
                ismask=True,
                duration=total_dur,
            )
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
            
            # Calculer dimensions finales selon le mode qualité. Pour TikTok, la
            # qualité n'a pas le droit de descendre sous 720 px sur la plus petite
            # dimension, sinon la plateforme refuse le média après l'appel Zernio.
            scale = quality_config["scale"]
            width, height = _resolve_export_dimensions(
                params.plateforme_cible,
                format_config,
                quality_config,
            )
            # TikTok refuse les cadences de test (10/15 FPS), même lorsque la
            # résolution réduite est volontaire. La qualité ne doit donc jamais
            # dégrader la cadence du fichier destiné à cette plateforme.
            fps = _resolve_export_fps(
                params.plateforme_cible,
                format_config,
                quality_config,
            )
            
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
                background_color=(params.branding_data or {}).get("background_color", "#000000"),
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

            # 4 — Audio : lecture directe depuis le stockage avant le rendu
            # texte, afin d'alimenter la visualisation avec le signal réel.
            audio_url = params.audio_url
            logger.info("VideoComposer: lecture audio depuis %s", audio_url)
            fd_audio, tmp_audio_path = tempfile.mkstemp(suffix=".mp3")
            try:
                audio_key = self._storage_key_from_url(audio_url, storage_service)
                audio_bytes = storage_service.get_object_bytes(audio_key)
                if not audio_bytes and "/storage/" in audio_key:
                    audio_bytes = storage_service.get_object_bytes(
                        audio_key.split("/storage/", 1)[1]
                    )
                if not audio_bytes and "/pipeline/" in audio_key:
                    audio_bytes = storage_service.get_object_bytes(
                        "pipeline/" + audio_key.split("/pipeline/", 1)[1]
                    )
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
            audio_duration = audio_clip.duration

            # 5 — Analyse FFT puis construction de la couche texte.
            profile = self._zones_profile(width, height, params.plateforme_cible)
            is_youtube = bool(params.plateforme_cible) and str(params.plateforme_cible).strip().lower() == "youtube"
            n_wave_bars = 96 if profile == "portrait" else (96 if is_youtube else 88)
            waveform_data = self._analyze_audio_fft(
                audio_clip, audio_duration, n_wave_bars, fps=12
            )

            font_path_obj = get_font_path("Roboto-Regular.ttf")
            font_path: Optional[str] = str(font_path_obj) if font_path_obj else None
            script_segments = _build_script_segments(params.script, params.timings)
            text_layer = self._build_text_layer(
                width=width,
                height=height,
                script_segments=script_segments,
                timings=params.timings,
                font_path=font_path,
                text_color=(params.branding_data or {}).get("text_color", "#ffffff"),
                audio_duration_ms=params.audio_duration_ms,
                header_bottom=header_bottom,
                platform=params.plateforme_cible,
                quality_scale=scale,
                waveform_data=waveform_data,
            )

            # 6 — Fixation de la durée sur les clips statiques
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
            
            # La cadence a déjà été normalisée par plateforme ci-dessus : les
            # paramètres de qualité restent réservés à la vitesse/au bitrate.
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
