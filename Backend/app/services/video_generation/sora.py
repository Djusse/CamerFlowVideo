import uuid
import requests
import json
import logging
import os
import tempfile
from dotenv import load_dotenv
from typing import Dict, Any, Optional
from app.models.enums import VideoFormat, VideoStatus
from .base import BaseVideoProvider

# Charger les variables d'env explicitement pour ce module
load_dotenv()

logger = logging.getLogger(__name__)

class SoraVideoProvider(BaseVideoProvider):
    @property
    def provider_type(self) -> str:
        return "sora"

    """
    Implémentation Sora-2 pour la génération vidéo via l'API officielle OpenAI.
    Endpoint: https://api.openai.com/v1/videos/generations
    Doc: https://platform.openai.com/docs/api-reference/video
    Modèles : sora-2, sora-2-pro
    """

    # Endpoints officiels OpenAI Sora
    # POST /v1/videos          → crée un job
    # GET  /v1/videos/{id}     → statut du job
    # GET  /v1/videos/{id}/content → télécharge le MP4
    BASE_URL        = "https://api.openai.com/v1/videos"
    STATUS_BASE_URL = "https://api.openai.com/v1/videos"

    # Valeurs acceptées par l'API Sora (testées le 2026-02-23)
    # seconds : '4', '8', '12'  (string obligatoire, pas int)
    # size    : '1280x720' (landscape 16:9), '720x1280' (portrait 9:16),
    #           '1792x1024' (landscape large), '1024x1792' (portrait large)
    VALID_SECONDS = [4, 8, 12]
    SIZE_MAP = {
        # VideoFormat enum value → size Sora acceptée
        "LANDSCAPE_16_9": "1280x720",   # 16:9  standard
        "VERTICAL_9_16":  "720x1280",   # 9:16  standard
        "LANDSCAPE_HD":   "1280x720",   # sora-2 ne supporte que 1280x720 pour le paysage
        "PORTRAIT_HD":    "720x1280",   # sora-2 ne supporte que 720x1280 pour le portrait
        "LANDSCAPE_FHD":  "1280x720",
        "PORTRAIT_FHD":   "720x1280",
    }

    def __init__(self, api_key: str = None):
        # load_dotenv() déjà appelé au niveau module — os.getenv() fonctionne ici
        self.api_key = api_key or os.getenv("SORA_API_KEY") or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            logger.warning("[Sora] Aucune clé API trouvée (SORA_API_KEY / OPENAI_API_KEY)")
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    @staticmethod
    def _map_duration_to_seconds(duration_sec: int) -> str:
        """
        Convertit une durée cible (en secondes) vers la valeur Sora la plus proche.
        Valeurs acceptées : '4', '8', '12'
        Ex: 45s → '12', 30s → '12', 10s → '8', 5s → '4'
        """
        valid = [4, 8, 12]
        closest = min(valid, key=lambda v: abs(v - duration_sec))
        return str(closest)

    def render_video(self,
                     script_content: str,
                     generation_params: Dict[str, Any],
                     output_format) -> str:
        """
        Initie la génération de vidéo avec Sora-2.
        Retourne l'ID de la tâche asynchrone (à poller via get_render_status).
        """
        # [MIGRATION V2] Removed — replaced by PipelineV2 (MoviePy local composer)
        # This method previously called https://api.openai.com/v1/videos (OpenAI Sora API)
        raise NotImplementedError(
            "[MIGRATION V2] SoraVideoProvider.render_video est désactivé. "
            "Utiliser PipelineV2 avec VideoComposer (MoviePy local) à la place."
        )
        # ---- Code Sora désactivé ci-dessous ----
        # model = os.getenv("SORA_MODEL", "sora-2")
        #
        # # --- Durée ---
        # duration_target = generation_params.get("duration_target_sec", 8)
        # logger.info(f"[Sora] Durée demandée : {duration_target} (type: {type(duration_target)})")
        # try:
        #     sora_seconds = self._map_duration_to_seconds(int(duration_target))
        #     logger.info(f"[Sora] Durée mappée pour Sora : {sora_seconds} secondes")
        # except (ValueError, TypeError):
        #     logger.warning(f"[Sora] Durée invalide : {duration_target}, repli sur '8'")
        #     sora_seconds = "8"
        #
        # # --- Format / Size ---
        # if hasattr(output_format, 'value'):
        #     fmt_str = output_format.value
        # else:
        #     fmt_str = str(output_format)
        # clean_fmt = fmt_str.split('.')[-1].upper()
        # sora_size = self.SIZE_MAP.get(clean_fmt, "1280x720")
        #
        # logger.info(f"[Sora] Payload: model={model}, seconds={sora_seconds}, size={sora_size}, format_in={fmt_str}")
        # prompt = self._construct_prompt(script_content, generation_params)
        # payload = {
        #     "model":   model,
        #     "prompt":  prompt,
        #     "seconds": sora_seconds,
        #     "size":    sora_size,
        # }
        #
        # logger.info(f"[Sora] POST {self.BASE_URL} | payload keys: {list(payload.keys())}")
        # try:
        #     response = requests.post(
        #         self.BASE_URL,
        #         headers=self.headers,
        #         json=payload,
        #         timeout=60
        #     )
        #     logger.info(f"[Sora] Réponse HTTP : {response.status_code}")
        #     if response.status_code not in (200, 202):
        #         logger.error(f"[Sora] Échec API {response.status_code} : {response.text[:500]}")
        #         response.raise_for_status()
        #     data = response.json()
        #     logger.info(f"[Sora] Réponse JSON keys: {list(data.keys())}")
        #     job_id = data.get("id")
        #     if job_id:
        #         logger.info(f"[Sora] Tâche créée : {job_id} | statut={data.get('status')}")
        #         return job_id
        #     if "data" in data and len(data["data"]) > 0:
        #         url = data["data"][0].get("url")
        #         if url:
        #             logger.info(f"[Sora] URL directe : {url}")
        #             return url
        #     raise Exception(f"Réponse inattendue de Sora : {data}")
        # except requests.exceptions.HTTPError as e:
        #     logger.error(f"[Sora] Erreur HTTP : {e.response.status_code} - {e.response.text[:300]}")
        #     raise Exception(f"Erreur API Sora : {e.response.status_code} - {e.response.text[:300]}")
        # except requests.exceptions.RequestException as e:
        #     logger.error(f"[Sora] Erreur réseau : {e}")
        #     raise Exception(f"Erreur réseau Sora : {str(e)}")

    def get_render_status(self, render_id: str) -> Dict[str, Any]:
        """
        Interroge l'API Sora pour le statut d'une tâche.
        Endpoint : GET /v1/videos/{id}
        Retourne : { status: 'processing'|'completed'|'failed', video_url, progress }
        """
        # [MIGRATION V2] Removed — replaced by PipelineV2 (MoviePy local composer)
        # This method previously called https://api.openai.com/v1/videos/{id} (OpenAI Sora API)
        raise NotImplementedError(
            "[MIGRATION V2] SoraVideoProvider.get_render_status est désactivé. "
            "Utiliser PipelineV2 avec VideoComposer (MoviePy local) à la place."
        )
        # ---- Code Sora désactivé ci-dessous ----
        # # Si render_id est déjà une URL (synchrone ou déjà prêt)
        # if render_id.startswith("http"):
        #     return {
        #         "render_id": render_id,
        #         "status":    "completed",
        #         "progress":  100,
        #         "video_url": render_id,
        #     }
        #
        # status_url = f"{self.STATUS_BASE_URL}/{render_id}"
        # logger.info(f"[Sora] GET {status_url}")
        #
        # try:
        #     response = requests.get(status_url, headers=self.headers, timeout=30)
        #     if response.status_code == 404:
        #         logger.warning(f"[Sora] Tâche introuvable : {render_id}")
        #         return {"render_id": render_id, "status": "failed", "progress": 0,
        #                 "error": "Job introuvable"}
        #     if response.status_code != 200:
        #         logger.error(f"[Sora] Statut HTTP inattendu : {response.status_code}")
        #         return {"render_id": render_id, "status": "processing", "progress": 0}
        #     data = response.json()
        #     logger.info(f"[Sora] Statut brut : {data.get('status')} | progress={data.get('progress')}")
        #     raw_status = data.get("status", "queued")
        #     status_map = {
        #         "queued":      "processing",
        #         "in_progress": "processing",
        #         "completed":   "completed",
        #         "failed":      "failed",
        #         "expired":     "failed",
        #     }
        #     mapped = status_map.get(raw_status, "processing")
        #     video_url = None
        #     if mapped == "completed":
        #         video_url = f"sora://{render_id}"
        #         logger.info(f"[Sora] Vidéo prête, accessible via /content endpoint")
        #     return {
        #         "render_id": render_id,
        #         "status":    mapped,
        #         "progress":  data.get("progress", 50 if raw_status == "in_progress" else 0),
        #         "video_url": video_url,
        #         "error":     data.get("error"),
        #     }
        # except Exception as e:
        #     logger.error(f"[Sora] Erreur lors de la vérification : {e}")
        #     return {"render_id": render_id, "status": "processing", "progress": 0}

    def download_video(self, video_url: str, local_path: str) -> bool:
        """
        Télécharge la vidéo finale Sora pour stockage local/MinIO.
        Gère l'authentification pour les URLs Sora.
        """
        # [MIGRATION V2] Removed — replaced by PipelineV2 (MoviePy local composer)
        # This method previously fetched from https://api.openai.com (OpenAI Sora API)
        raise NotImplementedError(
            "[MIGRATION V2] SoraVideoProvider.download_video est désactivé. "
            "Utiliser PipelineV2 avec VideoComposer (MoviePy local) à la place."
        )
        # ---- Code Sora désactivé ci-dessous ----
        # try:
        #     logger.info(f"[Sora] Téléchargement : {video_url}")
        #     headers = {}
        #     if "api.openai.com" in video_url:
        #         headers = {"Authorization": f"Bearer {self.api_key}"}
        #     response = requests.get(video_url, stream=True, timeout=300, headers=headers)
        #     response.raise_for_status()
        #     with open(local_path, "wb") as f:
        #         for chunk in response.iter_content(chunk_size=8192):
        #             f.write(chunk)
        #     logger.info(f"[Sora] Téléchargement réussi : {local_path} ({os.path.getsize(local_path)} bytes)")
        #     return True
        # except Exception as e:
        #     logger.error(f"[Sora] Échec du téléchargement : {e}")
        #     return False

    def _construct_prompt(self, script: str, params: Dict[str, Any]) -> str:
        """
        Transforme le script structuré en une invite textuelle riche pour Sora-2.
        Sora excelle avec des descriptions narratives et visuelles détaillées.
        """
        style     = params.get("editorial_style", "cinematic, high quality, 4k")
        objective = params.get("objective", "informational")

        prompt_parts = [
            f"Video Style: {style}.",
            f"Goal: {objective}.",
            "Narrative Flow:",
        ]

        try:
            scenes = json.loads(script)
            if isinstance(scenes, list):
                for scene in scenes:
                    idx     = scene.get("index", "")
                    visual  = scene.get("visual_description", "")
                    narration = scene.get("narration", "")
                    prompt_parts.append(
                        f"- Scene {idx}: {visual}. Narration: {narration}"
                    )
            else:
                prompt_parts.append(script[:2000])
        except json.JSONDecodeError:
            prompt_parts.append(script[:2000])

        prompt_parts.append(
            "\nTechnical: photorealistic, professional lighting, "
            "smooth scene transitions, character and environment consistency."
        )

        return " ".join(prompt_parts)
