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
}

_DEFAULT_RESOLUTION = (1080, 1920)


# ---------------------------------------------------------------------------
# Dataclass
# ---------------------------------------------------------------------------


@dataclass
class VideoCompositionParams:
    """Paramètres d'entrée pour la composition vidéo."""

    script: str
    legende: str
    timings: List[Any]  # List[WordTiming] from srt_generator / tts_service
    audio_url: str  # URL MinIO du MP3
    publication_type: str  # "video"
    plateforme_cible: str  # "TikTok" | "Facebook" | "LinkedIn"

    # Branding
    primary_color: str = "#1a1a2e"
    secondary_color: str = "#16213e"
    background_image_url: Optional[str] = None
    logo_url: Optional[str] = None
    branding_data: Optional[dict] = field(default=None)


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

        # --- Dégradé programmatique ---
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
    ) -> "CompositeVideoClip":
        """
        Construit la couche de branding :
          - Voile semi-transparent noir (50 % opacité) couvrant toute la surface
          - Logo PNG (si disponible) positionné en bas à droite avec 5 % de marge

        Ne lève jamais d'exception si le logo est absent ou inaccessible.

        Returns:
            CompositeVideoClip contenant le voile et, éventuellement, le logo.
        """
        if not _MOVIEPY_AVAILABLE:
            raise ImportError(_MP_IMPORT_ERROR)

        import numpy as np
        from PIL import Image

        # --- Voile semi-transparent ---
        # On construit une image RGBA noire à 50 % via numpy, puis on la wrap
        # dans un ImageClip pour éviter les problèmes de compatibilité API entre
        # MoviePy 1.x et les différentes versions de with_opacity / set_opacity.
        veil_rgba = np.zeros((height, width, 4), dtype=np.uint8)
        veil_rgba[:, :, 3] = 128  # 50 % opacité (255 * 0.5)
        veil_clip = ImageClip(veil_rgba, ismask=False)

        clips = [veil_clip]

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

                # Redimensionner à 15 % de la largeur (conservation du ratio)
                logo_target_width = int(width * 0.15)
                ratio = logo_target_width / logo_img.width
                logo_target_height = int(logo_img.height * ratio)
                logo_img = logo_img.resize(
                    (logo_target_width, logo_target_height), Image.LANCZOS
                )

                logo_array = np.array(logo_img)
                logo_clip = ImageClip(logo_array, ismask=False)

                # Position : coin inférieur droit avec 5 % de marge
                margin_x = int(width * 0.05)
                margin_y = int(height * 0.05)
                pos_x = width - logo_target_width - margin_x
                pos_y = height - logo_target_height - margin_y

                logo_clip = logo_clip.set_position((pos_x, pos_y))
                clips.append(logo_clip)

            except Exception as exc:
                logger.warning(
                    "VideoComposer: impossible de charger le logo (%s). "
                    "La couche de branding n'inclura pas de logo.",
                    exc,
                )

        return CompositeVideoClip(clips, size=(width, height), use_bgr_color_conv=False)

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
    ) -> "CompositeVideoClip":
        """
        Construit la couche de texte animé synchronisé avec les timings TTS.

        Chaque timing définit un segment (offset_ms, duration_ms). Si le
        nombre de segments et de timings diffère, on aligne sur le minimum.

        Chaque TextClip reçoit :
          - police : font_path (Roboto) ou "Arial" en fallback
          - taille : ~60 px pour 1080 px de large, proportionnel à la résolution
          - couleur : blanc
          - méthode : "caption" avec largeur max à 90 % de la largeur vidéo
          - effet : fade-in 0.3 s
          - position : centré horizontalement, 5 % du bas

        Returns:
            CompositeVideoClip contenant tous les segments texte.
        """
        if not _MOVIEPY_AVAILABLE:
            raise ImportError(_MP_IMPORT_ERROR)

        from moviepy.video.fx.all import fadein

        font = font_path if font_path else "Arial"
        fontsize = max(30, int(60 * width / 1080))
        text_width = int(width * 0.9)
        margin_bottom = int(height * 0.05)

        text_clips: List["TextClip"] = []

        n = min(len(script_segments), len(timings))

        for i in range(n):
            segment = script_segments[i]
            timing = timings[i]

            if not segment.strip():
                continue

            start_sec = getattr(timing, "offset_ms", 0) / 1000.0
            duration_sec = getattr(timing, "duration_ms", 1000) / 1000.0

            if duration_sec <= 0:
                duration_sec = 1.0

            try:
                clip = (
                    TextClip(
                        segment,
                        font=font,
                        fontsize=fontsize,
                        color="white",
                        method="caption",
                        size=(text_width, None),
                        align="center",
                    )
                    .set_start(start_sec)
                    .set_duration(duration_sec)
                    .fx(fadein, 0.3)
                )

                # Position : centré horizontalement, ancrée au bas avec marge
                clip = clip.set_position(
                    lambda t, clip=clip: (
                        "center",
                        height - clip.h - margin_bottom,
                    )
                )

                text_clips.append(clip)

            except Exception as exc:
                logger.warning(
                    "VideoComposer: impossible de créer le TextClip pour le segment %d (%s)",
                    i,
                    exc,
                )

        if not text_clips:
            # Retourner un clip vide et transparent pour que CompositeVideoClip reste valide
            import numpy as np

            empty = ImageClip(
                np.zeros((height, width, 4), dtype=np.uint8), ismask=False
            )
            return CompositeVideoClip([empty], size=(width, height))

        return CompositeVideoClip(text_clips, size=(width, height))

    # ------------------------------------------------------------------
    # compose — méthode principale
    # ------------------------------------------------------------------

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

            # 1 — Résolution
            width, height = self.RESOLUTIONS.get(
                params.plateforme_cible, _DEFAULT_RESOLUTION
            )
            logger.info(
                "VideoComposer: composition %s×%s pour %s — batch=%s row=%s",
                width, height, params.plateforme_cible, batch_id, row_id,
            )

            # 2 — Fond
            background = self._build_background(
                width=width,
                height=height,
                background_image_url=params.background_image_url,
                primary_color=params.primary_color,
                secondary_color=params.secondary_color,
            )

            # 3 — Branding overlay
            branding = self._build_branding_overlay(
                width=width,
                height=height,
                logo_url=params.logo_url,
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
            )

            # 6 — Audio : téléchargement depuis MinIO vers un fichier temporaire
            logger.info("VideoComposer: téléchargement de l'audio depuis %s", params.audio_url)
            fd_audio, tmp_audio_path = tempfile.mkstemp(suffix=".mp3")
            try:
                with httpx.Client(follow_redirects=True, timeout=60.0) as client:
                    response = client.get(params.audio_url)
                    response.raise_for_status()
                with os.fdopen(fd_audio, "wb") as f:
                    f.write(response.content)
            except Exception:
                os.close(fd_audio)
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
            video.write_videofile(
                tmp_video_path,
                codec="libx264",
                audio_codec="aac",
                fps=30,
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
    """
    Regroupe les mots du script en segments de `words_per_segment` mots,
    en alignant sur le nombre de timings disponibles.

    Chaque segment correspond à un bloc de timings (un TextClip).
    Si le script et les timings ne s'alignent pas parfaitement, le surplus
    de mots est distribué au dernier segment.

    Returns:
        Liste de chaînes de longueur len(timings) (rembourrage vide si besoin).
    """
    if not timings:
        return []

    words = script.split()
    n_timings = len(timings)

    if not words:
        return [""] * n_timings

    # Distribuer les mots en n_timings segments
    segments: List[str] = []
    chunk_size = max(1, len(words) // n_timings)
    idx = 0

    for i in range(n_timings):
        if i == n_timings - 1:
            # Dernier segment : prend tous les mots restants
            chunk = words[idx:]
        else:
            chunk = words[idx: idx + chunk_size]
            idx += chunk_size
        segments.append(" ".join(chunk))

    return segments
