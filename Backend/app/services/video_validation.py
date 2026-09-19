"""Validation technique des vidéos avant publication sur TikTok."""

from __future__ import annotations

import logging
import os
import tempfile
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from app.services.storage_service import StorageService

logger = logging.getLogger(__name__)

TIKTOK_MIN_FPS = 23.0
TIKTOK_MAX_FPS = 60.0

# TikTok exige 720 px au minimum sur la plus petite dimension du média.
# En dessous, l'API répond ``picture_size_check_failed`` après avoir accepté la
# requête, ce qui fait échouer la ligne tardivement et sans valeur ajoutée : le
# contrôle local permet de diagnostiquer immédiatement un rendu trop petit.
TIKTOK_MIN_SHORT_SIDE = int(os.getenv("TIKTOK_MIN_SHORT_SIDE", "720"))


class TikTokVideoValidationError(ValueError):
    """La vidéo ne respecte pas les contraintes techniques TikTok."""


def validate_tiktok_video_fps(
    video_reference: str,
    storage_service: "StorageService",
) -> Optional[float]:
    """Vérifie le FPS réel d'une vidéo disponible dans le stockage local.

    ``None`` signifie que la référence ne peut pas être lue localement (par
    exemple une ancienne URL externe). Dans ce cas, la validation réseau déjà
    effectuée par le service de stockage reste applicable. Lorsqu'un fichier est
    disponible, toute erreur de lecture ou cadence hors plage bloque la
    publication afin de ne jamais envoyer un média invalide à Zernio.
    """
    video_bytes = storage_service.get_video_bytes(video_reference)
    if video_bytes is None:
        logger.info(
            "Validation FPS TikTok ignorée : fichier non disponible localement (%s)",
            video_reference,
        )
        return None

    temporary_path: Optional[str] = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as temporary_file:
            temporary_file.write(video_bytes)
            temporary_path = temporary_file.name

        # Import différé : MoviePy/FFmpeg est optionnel au démarrage et n'est
        # requis ici que lorsqu'une vidéo doit réellement être publiée.
        from moviepy.editor import VideoFileClip

        clip = VideoFileClip(temporary_path)
        try:
            fps = float(clip.fps or 0)
            # La résolution est lue sur le même clip que le FPS : inutile de
            # rouvrir le média pour un second contrôle.
            size = getattr(clip, "size", None)
        finally:
            clip.close()

        if not TIKTOK_MIN_FPS <= fps <= TIKTOK_MAX_FPS:
            raise TikTokVideoValidationError(
                "Publication TikTok bloquée avant envoi : la vidéo est encodée à "
                f"{fps:g} FPS. TikTok exige une cadence comprise entre "
                f"{TIKTOK_MIN_FPS:g} et {TIKTOK_MAX_FPS:g} FPS."
            )

        if size and len(size) == 2:
            width, height = int(size[0]), int(size[1])
            short_side = min(width, height)
            if short_side < TIKTOK_MIN_SHORT_SIDE:
                raise TikTokVideoValidationError(
                    "Publication TikTok bloquée avant envoi : la vidéo est rendue "
                    f"en {width}×{height} px, soit {short_side} px de côté le plus "
                    f"court. TikTok exige au minimum {TIKTOK_MIN_SHORT_SIDE} px "
                    "sur la plus petite dimension (720p). Augmentez la qualité de "
                    "génération dans les paramètres vidéo."
                )
            logger.info(
                "Validation résolution TikTok réussie : %d×%d px", width, height
            )

        logger.info("Validation FPS TikTok réussie : %.3f FPS", fps)
        return fps
    except TikTokVideoValidationError:
        raise
    except Exception as exc:
        raise TikTokVideoValidationError(
            "Publication TikTok bloquée avant envoi : impossible de vérifier la "
            f"cadence réelle de la vidéo ({exc})."
        ) from exc
    finally:
        if temporary_path:
            try:
                os.remove(temporary_path)
            except OSError:
                logger.debug("Impossible de supprimer le fichier temporaire FPS", exc_info=True)
