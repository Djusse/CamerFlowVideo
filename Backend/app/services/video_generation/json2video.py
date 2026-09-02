import logging
import os
import requests
import json
from typing import Dict, Any, Optional
from app.models.enums import VideoFormat, VideoStatus
from .base import BaseVideoProvider

logger = logging.getLogger(__name__)

# Familles de polices supportées par JSON2Video
SUPPORTED_FONTS = {"Roboto", "Open Sans", "Montserrat", "Oswald", "Lato", "Raleway", "Poppins"}

def _safe_font(font: Optional[str]) -> str:
    """Garantit l'utilisation d'une police reconnue par le moteur de rendu."""
    if font and font in SUPPORTED_FONTS:
        return font
    return "Roboto"

def _hex_with_alpha(hex_color: str, opacity: float = 1.0) -> str:
    """
    Convertit code HEX classique (#RRGGBB) en format avec canal alpha (#RRGGBBAA)
    requis par l'API JSON2Video pour la transparence.
    """
    hex_color = hex_color.lstrip("#")
    if len(hex_color) == 6:
        alpha = int(round(opacity * 255))
        return f"#{hex_color}{alpha:02x}"
    return f"#2563eb{int(round(opacity * 255)):02x}"


class JSON2VideoProvider(BaseVideoProvider):
    """
    Implémentation concrète pour la génération de vidéos via l'API JSON2Video.
    Ce service transforme un script structuré en une vidéo MP4 complète
    en appliquant l'identité visuelle (branding) de l'entreprise.
    """
    
    @property
    def provider_type(self) -> str:
        return "json2video"

    BASE_URL = "https://api.json2video.com/v2"

    def __init__(self, api_key: str = None):
        self._custom_api_key = api_key

    def _get_api_key(self) -> Optional[str]:
        return self._custom_api_key or os.getenv("JSON2VIDEO_API_KEY")

    def _get_headers(self) -> Dict[str, str]:
        api_key = self._get_api_key()
        return {
            "x-api-key": api_key,
            "Content-Type": "application/json"
        }

    # ─── Payload Builder (Logique de Mise en Page Vidéo) ────────────────────

    @staticmethod
    def _parse_resolution(resolution: str):
        """Détermine la largeur et hauteur en pixels à partir d'une chaîne (ex: '1920x1080')."""
        try:
            w, h = resolution.lower().split("x")
            return int(w), int(h)
        except Exception:
            return 1920, 1080

    def _build_movie_payload(
        self,
        scenes: list,
        resolution: str,
        voice: str,
        branding: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Construit le JSON complexe definissant la structure de la vidéo.
        
        Logique de composition par scène :
        1. Background : Couleur unie (primaire du branding).
        2. Audio : Synthèse vocale (TTS) du script de la scène.
        3. Visuel Narration : Texte du script centré à mi-hauteur.
        4. Bloc Contact : Informations Megasoft fixes en haut à gauche.
        5. Bannière Bas : Signature marque (Nom + Slogan).
        6. Sous-titres : Synchronisation automatique au niveau racine du film.
        """
        # --- Extraction et Fallbacks du Branding ---
        b = branding or {}
        company_name    = b.get("company_name") or ""
        tagline         = b.get("tagline") or ""
        logo_url        = b.get("logo_url") or ""
        primary_color   = b.get("primary_color") or "#1a1a2e"
        secondary_color = b.get("secondary_color") or "#ffffff"
        font_family     = _safe_font(b.get("font_family") or "Roboto")

        # Nettoyage URL logo pour éviter les erreurs de formatage
        if logo_url and logo_url.startswith("http://https://"):
            logo_url = logo_url.replace("http://https://", "https://")

        # Dimensions dynamiques
        frame_w, frame_h = self._parse_resolution(resolution)
        
        # Couleur secondaire transparente pour les éléments de fond
        rest_color = _hex_with_alpha(
            secondary_color.lstrip("#") if secondary_color.startswith("#") else secondary_color,
            0.45
        )

        # Tailles de police adaptatives (Mobile vs Desktop)
        narration_font_size  = 52 if frame_h >= 1920 else 36
        subtitle_font_size   = 58 if frame_h >= 1920 else 42
        contact_font_size    = 22 if frame_h >= 1920 else 15

        # Zones de positionnement verticales (en %)
        contact_y = 0
        contact_w = int(frame_w * 0.40)      # 40% Largeur
        contact_h = int(frame_h * 0.28)      # 28% Hauteur (Zone haute)

        narration_y = int(frame_h * 0.38)    # Début zone texte à 38%
        narration_h = int(frame_h * 0.50)    # Zone centrale

        movie_scenes = []

        for idx, scene in enumerate(scenes):
            narration = scene.get("narration", "").strip()

            # Estimation temporelle basée sur le débit de parole moyen
            word_count = len(narration.split()) if narration else 10
            scene_duration = max(4, round(word_count / 2.5))

            elements = []

            # A. Audio Narration
            if narration:
                elements.append({
                    "type":  "voice",
                    "text":  narration,
                    "voice": voice,
                    "start": 0.0,
                })

            # B. Texte narration affiché (Visuel)
            if narration:
                elements.append({
                    "type":     "text",
                    "text":     narration,
                    "duration": scene_duration,
                    "start":    0,
                    "x":        int(frame_w * 0.05), # Marges de 5%
                    "y":        narration_y,
                    "width":    int(frame_w * 0.90), # 90% Largeur utile
                    "height":   narration_h,
                    "settings": {
                        "font-family":  font_family,
                        "font-size":    narration_font_size,
                        "color":        secondary_color,
                        "font-weight":  "bold",
                        "line-height":  1.4,
                    },
                })

            # C. Bloc Contact institutionnel (Megasoft)
            CONTACT_TEXT = (
                "SITE INTERNET: www.megasoftcm.com\n"
                "EMAIL: megasoft@megasoftcm.com\n"
                "TEL: (+237) 222 318 123 / 657 355 858\n"
                "LOCALISATION: YAOUNDE - PO BOX: 7136\n"
                "Biyem-Assi Lac Après la station-service en venant du carrefour Acacia.\n"
                "Première entrée à droite après le pont"
            )
            elements.append({
                "type":     "text",
                "text":     CONTACT_TEXT,
                "duration": scene_duration,
                "start":    0,
                "x":        0,
                "y":        contact_y,
                "width":    contact_w,
                "height":   contact_h,
                "settings": {
                    "font-family": font_family,
                    "font-size":   contact_font_size,
                    "color":       secondary_color,
                    "font-weight": "bold",
                    "line-height": 1.7,
                    "text-align":  "left",
                },
            })

            # D. Signature Marque (Bandeau de bas de page)
            if company_name:
                brand_text = company_name
                if tagline:
                    brand_text = f"{company_name}  ·  {tagline}"
                banner_y = int(frame_h * 0.91)
                elements.append({
                    "type":     "text",
                    "text":     brand_text,
                    "duration": scene_duration,
                    "start":    0,
                    "x":        0,
                    "y":        banner_y,
                    "width":    frame_w,
                    "settings": {
                        "font-family": font_family,
                        "font-size":   18,
                        "color":       rest_color,
                    },
                })

            movie_scenes.append({
                "comment":          f"Scene {idx + 1}",
                "background-color": primary_color,
                "elements":         elements,
            })

        # E. Sous-titres haute visibilité (Racine du Movie)
        movie_elements = [
            {
                "type": "subtitles",
                "settings": {
                    "font-family":        font_family,
                    "font-size":          subtitle_font_size,
                    "word-color":         secondary_color,
                    "line-color":         rest_color,
                    "max-words-per-line": 4,
                    "style":              "classic-progressive",
                    "position":           "center-bottom",
                },
            }
        ]

        return {
            "resolution": resolution,
            "quality":    "high",
            "elements":   movie_elements,
            "scenes":     movie_scenes,
        }

    # ─── Méthodes Publiques (Interface BaseVideoProvider) ──────────────────

    def render_video(
        self,
        script_content: str,
        generation_params: Dict[str, Any],
        output_format: VideoFormat,
    ) -> str:
        """
        Démarre le processus de rendu vidéo sur le cloud JSON2Video.
        Retourne l'ID du projet/rendu pour le suivi asynchrone.
        """
        # [MIGRATION V2] Removed — replaced by PipelineV2 (MoviePy local composer)
        # This method previously called https://api.json2video.com/v2/movies (JSON2Video API)
        raise NotImplementedError(
            "[MIGRATION V2] JSON2VideoProvider.render_video est désactivé. "
            "Utiliser PipelineV2 avec VideoComposer (MoviePy local) à la place."
        )
        # ---- Code JSON2Video désactivé ci-dessous ----
        # api_key = self._get_api_key()
        # if not api_key:
        #     raise ValueError("Clé API JSON2Video manquante")
        # if hasattr(output_format, "value"):
        #     fmt_str = output_format.value
        # else:
        #     fmt_str = str(output_format)
        # clean_fmt = fmt_str.split(".")[-1].upper()
        # resolution_map = {
        #     "LANDSCAPE_HD":  "1280x720",
        #     "LANDSCAPE_FHD": "1920x1080",
        #     "PORTRAIT_HD":   "720x1280",
        #     "PORTRAIT_FHD":  "1080x1920",
        #     "LANDSCAPE_16_9": "1280x720",
        #     "VERTICAL_9_16":  "720x1280",
        # }
        # resolution = resolution_map.get(clean_fmt, "1920x1080")
        # scenes = []
        # try:
        #     raw = json.loads(script_content) if isinstance(script_content, str) else script_content
        #     if isinstance(raw, list):
        #         scenes = raw
        #     elif isinstance(raw, dict):
        #         scenes = raw.get("scenes", [raw])
        # except (json.JSONDecodeError, TypeError):
        #     scenes = [{"narration": str(script_content), "visual_description": ""}]
        # if not scenes:
        #     scenes = [{"narration": "Génération MegaFlow.", "visual_description": ""}]
        # voice    = generation_params.get("voice", "fr-FR-DeniseNeural")
        # branding = generation_params.get("branding")
        # movie_json = self._build_movie_payload(scenes, resolution, voice, branding)
        # logger.info(f"[JSON2Video] Requête de rendu envoyée ({resolution}, {len(scenes)} scènes)")
        # try:
        #     response = requests.post(
        #         f"{self.BASE_URL}/movies",
        #         headers=self._get_headers(),
        #         json=movie_json,
        #         timeout=60,
        #     )
        #     if response.status_code not in (200, 201, 202):
        #         logger.error(f"[JSON2Video] API Error {response.status_code}")
        #         response.raise_for_status()
        #     result = response.json()
        #     project_id = result.get("project")
        #     if project_id:
        #         return project_id
        #     raise Exception(f"Echec création projet : {result}")
        # except Exception as e:
        #     logger.error(f"[JSON2Video] Erreur Critique : {str(e)}")
        #     raise

    def get_render_status(self, render_id: str) -> Dict[str, Any]:
        """Récupère l'état d'avancement du rendu depuis l'API JSON2Video."""
        # [MIGRATION V2] Removed — replaced by PipelineV2 (MoviePy local composer)
        # This method previously called https://api.json2video.com/v2/movies (JSON2Video API)
        raise NotImplementedError(
            "[MIGRATION V2] JSON2VideoProvider.get_render_status est désactivé. "
            "Utiliser PipelineV2 avec VideoComposer (MoviePy local) à la place."
        )
        # ---- Code JSON2Video désactivé ci-dessous ----
        # if not render_id:
        #     return {"status": "failed", "error": "ID manquant"}
        # if render_id.startswith("http"):
        #     return {
        #         "render_id": render_id,
        #         "status": "completed",
        #         "progress": 100,
        #         "video_url": render_id,
        #     }
        # try:
        #     response = requests.get(
        #         f"{self.BASE_URL}/movies",
        #         headers=self._get_headers(),
        #         params={"project": render_id},
        #         timeout=30,
        #     )
        #     if response.status_code != 200:
        #         return {"render_id": render_id, "status": "processing", "progress": 0}
        #     data = response.json()
        #     if data.get("success"):
        #         movie = data.get("movie", {})
        #         j2v_status = movie.get("status")
        #         if j2v_status in ["finished", "done"]:
        #             return {"render_id": render_id, "status": "completed", "progress": 100, "video_url": movie.get("url")}
        #         elif j2v_status == "error":
        #             return {"render_id": render_id, "status": "failed", "error": movie.get("message", "Erreur moteur JSON2Video")}
        #         else:
        #             return {"render_id": render_id, "status": "processing", "progress": 50}
        #     else:
        #         return {"render_id": render_id, "status": "failed", "error": "API Error"}
        # except Exception as e:
        #     logger.error(f"[JSON2Video] Poll Status Error : {e}")
        #     return {"render_id": render_id, "status": "processing", "progress": 0}

    def download_video(self, video_url: str, local_path: str) -> bool:
        """Récupère le fichier binaire MP4 depuis le CDN de JSON2Video et le stocke localement."""
        # [MIGRATION V2] Removed — replaced by PipelineV2 (MoviePy local composer)
        # This method previously fetched from the JSON2Video CDN
        raise NotImplementedError(
            "[MIGRATION V2] JSON2VideoProvider.download_video est désactivé. "
            "Utiliser PipelineV2 avec VideoComposer (MoviePy local) à la place."
        )
        # ---- Code JSON2Video désactivé ci-dessous ----
        # try:
        #     logger.info(f"[JSON2Video] Début du rapatriement : {video_url}")
        #     response = requests.get(video_url, stream=True, timeout=300)
        #     response.raise_for_status()
        #     with open(local_path, "wb") as f:
        #         for chunk in response.iter_content(chunk_size=8192):
        #             f.write(chunk)
        #     logger.info(f"[JSON2Video] Sauvegarde locale terminée.")
        #     return True
        # except Exception as e:
        #     logger.error(f"[JSON2Video] Échec du téléchargement : {e}")
        #     return False
