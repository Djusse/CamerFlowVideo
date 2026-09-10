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
  Facebook → 1080×1920 (9:16)
  LinkedIn → 1920×1080 (16:9)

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
RESOLUTIONS: dict[str, tuple[int, int]] = {
    "TikTok": (1080, 1920),
    "Facebook": (1080, 1920),
    "LinkedIn": (1920, 1080),
    "YouTube": (1920, 1080),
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
    
    PLATFORM_FORMATS = {
        "TikTok": {"width": 1080, "height": 1920, "fps": 30, "ratio": "9:16"},  # Portrait
        "LinkedIn": {"width": 1920, "height": 1080, "fps": 30, "ratio": "16:9"},  # Paysage
        "YouTube": {"width": 1920, "height": 1080, "fps": 30, "ratio": "16:9"},  # Paysage
        "Facebook": {"width": 1080, "height": 1080, "fps": 30, "ratio": "1:1"},  # Carré
    }
    DEFAULT_FORMAT = {"width": 1080, "height": 1920, "fps": 30, "ratio": "9:16"}  # TikTok par défaut

    RESOLUTIONS: dict[str, tuple[int, int]] = RESOLUTIONS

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

    def _build_branding_overlay(
        self,
        width: int,
        height: int,
        logo_url: Optional[str],
        title: Optional[str] = None,
        branding_data: Optional[dict] = None,
        # CORRECTION : legende retiré - pas nécessaire pour la composition vidéo
    ) -> "CompositeVideoClip":
        """
        Construit la couche de branding :
          - Voile semi-transparent noir (50 % opacité) couvrant toute la surface
          - En-tête centré : titre (product title) + séparateur + infos entreprise (32pt)
          - Logo PNG (si disponible) positionné en bas à droite avec 5 % de marge

        Ne lève jamais d'exception si le logo est absent ou inaccessible.

        Returns:
            CompositeVideoClip contenant le voile et, éventuellement, le logo.
        """
        if not _MOVIEPY_AVAILABLE:
            raise ImportError(_MP_IMPORT_ERROR)

        import numpy as np
        from PIL import Image, ImageDraw, ImageFont

        # --- Voile semi-transparent ---
        veil_rgba = np.zeros((height, width, 4), dtype=np.uint8)
        veil_rgba[:, :, 3] = 120  # 47 % opacité
        veil_clip = ImageClip(veil_rgba, ismask=False)

        clips = [veil_clip]

        # --- Bannière d'en-tête (titre + séparateur + infos entreprise, centré, SANS CADRE BLEU) ---
        try:
            # Polices — fallback DejaVu si Roboto absent
            font_bold_p = str(
                get_font_path("Roboto-Bold.ttf")
                or "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
            )

            # Dimensions adaptatives par format
            if height > width:  # 9:16 (TikTok/Shorts)
                title_pt = max(24, int(56 * width / 1080))
                info_pt = max(14, int(30 * width / 1080))
                top_margin_ratio = 0.08
            elif width > height:  # 16:9 (YouTube/LinkedIn)
                title_pt = max(22, int(48 * width / 1920))
                info_pt = max(13, int(24 * width / 1920))
                top_margin_ratio = 0.06
            else:  # 4:5 (LinkedIn portrait court)
                title_pt = max(22, int(44 * width / 1080))
                info_pt = max(13, int(26 * width / 1080))
                top_margin_ratio = 0.07

            try:
                title_font = ImageFont.truetype(font_bold_p, title_pt)
            except Exception:
                title_font = ImageFont.load_default()

            # Mesureur utilisé pour le découpage et le dessin du texte.
            dummy = ImageDraw.Draw(Image.new("RGBA", (1, 1)))

            # Titre de la vidéo (nom du produit / titre spécifié, pas la légende complète)
            raw_title = (title or "").strip()
            if not raw_title:
                # CORRECTION : utiliser titre par défaut au lieu de legende
                raw_title = "CAMERFLOW VIDEO"

            video_title = raw_title.upper()

            # AMÉLIORATION : Découpage intelligent du titre selon la largeur réelle
            # au lieu d'une limite fixe de 26 caractères
            words_t = video_title.split()
            lines_title = []
            cur_line = []
            
            # Largeur maximale : 90% de la largeur de l'écran
            max_text_width = int(width * 0.90)
            
            for w_t in words_t:
                test_line = " ".join(cur_line + [w_t])
                # Mesurer la largeur réelle du texte
                bbox = dummy.textbbox((0, 0), test_line, font=title_font)
                text_width = bbox[2] - bbox[0]
                
                if text_width <= max_text_width:
                    cur_line.append(w_t)
                else:
                    if cur_line:
                        lines_title.append(" ".join(cur_line))
                    cur_line = [w_t]
            
            if cur_line:
                lines_title.append(" ".join(cur_line))
            
            # Si le titre est trop long (plus de 3 lignes), réduire la taille de police
            if len(lines_title) > 3:
                logger.warning(
                    "Titre trop long (%d lignes), réduction taille police", 
                    len(lines_title)
                )
                # Réduire la taille de 20%
                title_pt = int(title_pt * 0.8)
                try:
                    title_font = ImageFont.truetype(font_bold_p, title_pt)
                except Exception:
                    title_font = ImageFont.load_default()
                
                # Recalculer avec la nouvelle police
                lines_title = []
                cur_line = []
                for w_t in words_t:
                    test_line = " ".join(cur_line + [w_t])
                    bbox = dummy.textbbox((0, 0), test_line, font=title_font)
                    text_width = bbox[2] - bbox[0]
                    
                    if text_width <= max_text_width:
                        cur_line.append(w_t)
                    else:
                        if cur_line:
                            lines_title.append(" ".join(cur_line))
                        cur_line = [w_t]
                
                if cur_line:
                    lines_title.append(" ".join(cur_line))
            
            logger.info(
                "Titre découpé en %d lignes : %s", 
                len(lines_title), 
                lines_title[:2]  # Afficher les 2 premières lignes dans les logs
            )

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
            # pas pousser le bloc sous-titres. On réduit donc progressivement
            # la police et on effectue un retour à la ligne intelligent.
            max_info_width = int(width * 0.86)
            title_heights = [
                dummy.textbbox((0, 0), lt, font=title_font)[3]
                - dummy.textbbox((0, 0), lt, font=title_font)[1]
                for lt in lines_title
            ]
            header_max_bottom = int(height * 0.58)

            def wrap_company_lines(font):
                wrapped = []
                for value in company_lines:
                    words = str(value).split()
                    current = ""
                    for word in words:
                        candidate = f"{current} {word}".strip()
                        bbox = dummy.textbbox((0, 0), candidate, font=font)
                        if current and bbox[2] - bbox[0] > max_info_width:
                            wrapped.append(current)
                            current = word
                        else:
                            current = candidate
                    if current:
                        wrapped.append(current)
                return wrapped

            info_font = ImageFont.load_default()
            info_lines = company_lines
            info_line_heights = []
            line_gap = 0
            for candidate_size in range(info_pt, 11, -1):
                try:
                    candidate_font = ImageFont.truetype(font_bold_p, candidate_size)
                except Exception:
                    candidate_font = ImageFont.load_default()
                candidate_lines = wrap_company_lines(candidate_font)
                candidate_heights = [
                    dummy.textbbox((0, 0), line, font=candidate_font)[3]
                    - dummy.textbbox((0, 0), line, font=candidate_font)[1]
                    for line in candidate_lines
                ]
                candidate_gap = max(4, int(candidate_size * 0.30))
                candidate_header_h = (
                    sum(title_heights)
                    + 15  # espace titre / séparateur
                    + 2  # ligne de séparation
                    + 25  # séparateur / coordonnées
                    + sum(candidate_heights)
                    + candidate_gap * max(0, len(candidate_lines) - 1)
                    + 12
                )
                if int(height * top_margin_ratio) + candidate_header_h <= header_max_bottom:
                    info_font = candidate_font
                    info_lines = candidate_lines
                    info_line_heights = candidate_heights
                    line_gap = candidate_gap
                    break
            else:
                # Cas extrême : conserver la plus petite police calculée.
                try:
                    info_font = ImageFont.truetype(font_bold_p, 11)
                except Exception:
                    info_font = ImageFont.load_default()
                info_lines = wrap_company_lines(info_font)
                info_line_heights = [
                    dummy.textbbox((0, 0), line, font=info_font)[3]
                    - dummy.textbbox((0, 0), line, font=info_font)[1]
                    for line in info_lines
                ]
                line_gap = 4

            # Calculer hauteurs des lignes de titre (déjà découpé intelligemment)
            info_total_h = sum(info_line_heights) + line_gap * max(0, len(info_lines) - 1)
            header_h = sum(title_heights) + 15 + 2 + 25 + info_total_h + 12

            header_img = Image.new("RGBA", (width, header_h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(header_img)

            # 1. Titre (Centré, SANS AUCUN CADRE BLEU/FOND)
            y_t = 0
            for lt in lines_title:
                bb = dummy.textbbox((0, 0), lt, font=title_font)
                tw = bb[2] - bb[0]
                th = bb[3] - bb[1]
                title_rgb = _hex_to_rgb(branding.get("text_color", "#000000"))
                draw.text(((width - tw) // 2, y_t), lt, font=title_font, fill=(*title_rgb, 255))
                y_t += th + 10

            # 2. Ligne de séparation fine centrée
            sep_y = y_t + 15
            sep_w = int(width * 0.45)
            draw.line(
                [((width - sep_w) // 2, sep_y), ((width + sep_w) // 2, sep_y)],
                fill=(70, 95, 130, 255),
                width=2,
            )

            # 3. Infos entreprise centrées, SANS CADRE
            y_cursor = sep_y + 25
            for idx, text in enumerate(info_lines):
                text_rgb = _hex_to_rgb(branding.get("text_color", "#000000"))
                fill_color = (*text_rgb, 255)
                bb = dummy.textbbox((0, 0), text, font=info_font)
                tw = bb[2] - bb[0]
                draw.text(((width - tw) // 2, y_cursor), text, font=info_font, fill=fill_color)
                line_height = bb[3] - bb[1]
                y_cursor += line_height + line_gap

            header_clip = ImageClip(np.array(header_img)).set_position(
                (0, int(height * top_margin_ratio))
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

                logo_target_width = int(width * 0.15)
                ratio = logo_target_width / logo_img.width
                logo_target_height = int(logo_img.height * ratio)
                logo_img = logo_img.resize(
                    (logo_target_width, logo_target_height), Image.LANCZOS
                )

                logo_array = np.array(logo_img)
                logo_clip = ImageClip(logo_array, ismask=False)

                margin_x = int(width * 0.05)
                margin_y = int(height * 0.05)
                pos_x = width - logo_target_width - margin_x
                pos_y = height - logo_target_height - margin_y

                logo_clip = logo_clip.set_position((pos_x, pos_y))
                clips.append(logo_clip)

            except Exception as exc:
                logger.warning("VideoComposer: impossible de charger le logo (%s).", exc)

        return CompositeVideoClip(clips, size=(width, height))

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
    ) -> "CompositeVideoClip":
        """
        Construit la couche de texte animé synchronisé avec les timings TTS.
        Simplifié pour garantir l'affichage des sous-titres comme dans le script de référence.
        """
        if not _MOVIEPY_AVAILABLE:
            raise ImportError(_MP_IMPORT_ERROR)

        from moviepy.video.fx.all import fadein
        from PIL import Image, ImageDraw, ImageFont
        import numpy as np

        # La résolution finale peut être réduite par VIDEO_QUALITY_MODE. Une
        # taille minimale fixe de 40 px rendait alors les sous-titres énormes
        # en mode low/test. La taille est proportionnelle à la largeur et
        # bornée pour rester lisible sur tous les formats.
        if height > width:
            sub_pt = int(48 * width / 1080)
        else:
            sub_pt = int(42 * width / 1920)
        sub_pt = max(18, min(58, sub_pt))
        try:
            font_obj = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', sub_pt)
        except Exception:
            font_obj = ImageFont.load_default()

        dummy_draw = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
        text_clips: List["ImageClip"] = []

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
            sub_y = int(height * 0.65) if height > width else int(height * 0.68)

            word_cursor = 0
            for i, scene_text in enumerate(script_segments):
                if not scene_text.strip():
                    continue

                words = scene_text.split()
                max_w = int(width * 0.88)

                # Réduire progressivement la police si le bloc est trop large
                # ou trop haut. Cela s'applique également aux rendus basse
                # résolution et évite le clipping des sous-titres.
                subtitle_font = font_obj
                lines = []
                while True:
                    lines, cur = [], []
                    for word in words:
                        test = " ".join(cur + [word])
                        bb = dummy_draw.textbbox((0, 0), test, font=subtitle_font)
                        if bb[2] - bb[0] <= max_w:
                            cur.append(word)
                        else:
                            if cur:
                                lines.append(" ".join(cur))
                            cur = [word]
                    if cur:
                        lines.append(" ".join(cur))

                    line_heights = [
                        dummy_draw.textbbox((0, 0), line, font=subtitle_font)[3]
                        - dummy_draw.textbbox((0, 0), line, font=subtitle_font)[1]
                        for line in lines
                    ]
                    block_height = sum(line_heights) + 10 * max(0, len(lines) - 1) + 20
                    if (len(lines) <= 3 and block_height <= int(height * 0.20)) or sub_pt <= 18:
                        break
                    sub_pt = max(18, int(sub_pt * 0.88))
                    try:
                        subtitle_font = ImageFont.truetype(
                            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                            sub_pt,
                        )
                    except Exception:
                        break

                line_heights = [
                    dummy_draw.textbbox((0, 0), line, font=subtitle_font)[3]
                    - dummy_draw.textbbox((0, 0), line, font=subtitle_font)[1]
                    for line in lines
                ]
                th = sum(line_heights) + 10 * (len(lines) - 1)
                pad_y = 10
                bh = th + pad_y * 2

                img = Image.new('RGBA', (width, bh), (0, 0, 0, 0))
                draw = ImageDraw.Draw(img)

                y_l = pad_y
                for line in lines:
                    bb = dummy_draw.textbbox((0, 0), line, font=subtitle_font)
                    tw = bb[2] - bb[0]
                    lh = bb[3] - bb[1]
                    draw.text(((width - tw) // 2, y_l), line, font=subtitle_font, fill=(*_hex_to_rgb(text_color), 255))
                    y_l += lh + 10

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

            wave_w = int(width * 0.42)
            wave_h = int(height * 0.035)
            sub_y = int(height * 0.65) if height > width else int(height * 0.68)
            wave_y = sub_y + int(height * 0.12)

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
            wave_clip = clip_rgb.set_mask(mask_clip).set_position(('center', wave_y))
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

            # 3 — Branding overlay
            branding = self._build_branding_overlay(
                width=width,
                height=height,
                logo_url=params.logo_url,
                title=params.title,
                branding_data=params.branding_data,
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
