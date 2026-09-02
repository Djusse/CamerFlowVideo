"""
Connecteur pour l'API Facebook Graph.
Implémente SocialProvider pour la publication de vidéos sur les Pages Facebook.
Upload vidéo en 3 étapes : initialisation, upload par chunks, finalisation.
Stocke les tokens chiffrés dans social_oauth_connections via oauth_manager.
"""

import os
import math
import logging
import requests
from typing import Dict, Any, Optional
from urllib.parse import urlencode

from app.services.interfaces.social_provider import SocialProvider
from app.core.config import settings
from app.core.exceptions import SocialPublishingError

logger = logging.getLogger(__name__)

# Taille d'un chunk pour l'upload vidéo (10 Mo)
CHUNK_SIZE_BYTES = 10 * 1024 * 1024

# Version de l'API Facebook Graph utilisée
GRAPH_API_VERSION = "v19.0"
GRAPH_API_BASE = f"https://graph.facebook.com/{GRAPH_API_VERSION}"


class FacebookConnector(SocialProvider):
    """
    Connecteur Facebook Graph API.

    Gère le flux OAuth 2.0 (authorization_url, échange de code, refresh)
    et l'upload vidéo en 3 étapes (start → upload chunks → finish)
    vers une Page Facebook.
    """

    @property
    def platform_name(self) -> str:
        return "FACEBOOK"

    def __init__(self):
        self.app_id = settings.FACEBOOK_APP_ID
        self.app_secret = settings.FACEBOOK_APP_SECRET
        self.redirect_uri = settings.OAUTH_REDIRECT_URI
        self.base_url = GRAPH_API_BASE

    # ------------------------------------------------------------------
    # OAuth 2.0
    # ------------------------------------------------------------------

    async def get_authorization_url(self) -> str:
        """
        Génère l'URL d'autorisation OAuth 2.0 Facebook.

        Les scopes demandés permettent de gérer les publications et de
        lire l'engagement sur les Pages Facebook.

        Returns:
            URL complète vers le dialogue d'autorisation Facebook.
        """
        if not self.app_id:
            raise SocialPublishingError(
                "FACEBOOK_APP_ID non configuré.", "Facebook"
            )

        params = {
            "client_id": self.app_id,
            "redirect_uri": self.redirect_uri or "",
            "scope": "pages_manage_posts,pages_read_engagement",
            "response_type": "code",
        }
        auth_url = f"https://www.facebook.com/dialog/oauth?{urlencode(params)}"
        logger.debug("URL d'autorisation Facebook générée.")
        return auth_url

    async def get_access_token(self, auth_code: str) -> Dict[str, Any]:
        """
        Échange le code d'autorisation contre un token d'accès utilisateur.

        Args:
            auth_code: Code renvoyé par Facebook après consentement utilisateur.

        Returns:
            Dictionnaire contenant access_token, token_type et expires_in.

        Raises:
            SocialPublishingError: En cas d'échec de l'échange.
        """
        if not self.app_id or not self.app_secret:
            raise SocialPublishingError(
                "FACEBOOK_APP_ID ou FACEBOOK_APP_SECRET non configurés.", "Facebook"
            )

        url = f"{self.base_url}/oauth/access_token"
        params = {
            "client_id": self.app_id,
            "client_secret": self.app_secret,
            "redirect_uri": self.redirect_uri or "",
            "code": auth_code,
        }

        try:
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            token_data = response.json()

            if "error" in token_data:
                raise SocialPublishingError(
                    f"Erreur Facebook : {token_data['error'].get('message', 'Inconnu')}",
                    "Facebook",
                )

            logger.info("Token d'accès Facebook obtenu avec succès.")
            return token_data

        except requests.exceptions.RequestException as exc:
            raise SocialPublishingError(str(exc), "Facebook") from exc

    async def refresh_token(self, token: str) -> Optional[str]:
        """
        Tente de prolonger la durée de vie d'un token via l'échange
        token court-terme → token long-terme de Facebook.

        Facebook ne propose pas de refresh token classique ; cette méthode
        échange un token court terme contre un token long terme (60 jours).

        Args:
            token: Token d'accès à prolonger.

        Returns:
            Nouveau token long-terme, ou None si l'opération échoue.
        """
        if not self.app_id or not self.app_secret:
            logger.warning("Refresh impossible : identifiants Facebook manquants.")
            return None

        url = f"{self.base_url}/oauth/access_token"
        params = {
            "grant_type": "fb_exchange_token",
            "client_id": self.app_id,
            "client_secret": self.app_secret,
            "fb_exchange_token": token,
        }

        try:
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()

            if "error" in data:
                logger.error(
                    "Échec du refresh token Facebook : %s",
                    data["error"].get("message", "Inconnu"),
                )
                return None

            new_token = data.get("access_token")
            if new_token:
                logger.info("Token Facebook prolongé avec succès.")
            return new_token

        except requests.exceptions.RequestException as exc:
            logger.error("Erreur réseau lors du refresh token Facebook : %s", exc)
            return None

    # ------------------------------------------------------------------
    # Upload vidéo (3 étapes — Chunked Transfer)
    # ------------------------------------------------------------------

    async def upload_video(
        self,
        video_path: str,
        title: str,
        description: str,
        access_token: str,
        page_id: str = "",
        **kwargs,
    ) -> Dict[str, Any]:
        """
        Uploade une vidéo sur une Page Facebook en 3 étapes.

        Étape 1 — Start : déclare l'upload et obtient upload_session_id + start_offset.
        Étape 2 — Transfer : envoie la vidéo par chunks jusqu'à end_offset == file_size.
        Étape 3 — Finish : finalise l'upload et publie la vidéo avec légende.

        Args:
            video_path:   Chemin local vers le fichier vidéo MP4.
            title:        Titre de la publication.
            description:  Légende de la publication.
            access_token: Token d'accès de la Page Facebook.
            page_id:      Identifiant de la Page Facebook cible.

        Returns:
            Dictionnaire avec status, video_id et post_id.

        Raises:
            SocialPublishingError: En cas d'erreur à n'importe quelle étape.
        """
        if not access_token:
            raise SocialPublishingError("Token d'accès manquant.", "Facebook")

        if not page_id:
            raise SocialPublishingError(
                "page_id est requis pour l'upload vidéo Facebook.", "Facebook"
            )

        if not os.path.isfile(video_path):
            raise SocialPublishingError(
                f"Fichier vidéo introuvable : {video_path}", "Facebook"
            )

        file_size = os.path.getsize(video_path)
        upload_url = f"{self.base_url}/{page_id}/videos"
        headers_auth = {"Authorization": f"Bearer {access_token}"}

        try:
            # --- Étape 1 : Start ---
            start_payload = {
                "upload_phase": "start",
                "file_size": file_size,
                "access_token": access_token,
            }
            start_resp = requests.post(
                upload_url, data=start_payload, timeout=60
            )
            start_resp.raise_for_status()
            start_data = start_resp.json()

            if "error" in start_data:
                raise SocialPublishingError(
                    f"Échec start upload : {start_data['error'].get('message')}",
                    "Facebook",
                )

            upload_session_id = start_data.get("upload_session_id")
            start_offset = int(start_data.get("start_offset", 0))
            end_offset = int(start_data.get("end_offset", min(CHUNK_SIZE_BYTES, file_size)))

            logger.info(
                "Upload Facebook démarré — session=%s, taille=%d octets",
                upload_session_id,
                file_size,
            )

            # --- Étape 2 : Upload par chunks ---
            with open(video_path, "rb") as video_file:
                while start_offset < file_size:
                    chunk_size = end_offset - start_offset
                    video_file.seek(start_offset)
                    chunk_data = video_file.read(chunk_size)

                    transfer_payload = {
                        "upload_phase": "transfer",
                        "upload_session_id": upload_session_id,
                        "start_offset": start_offset,
                        "access_token": access_token,
                    }
                    transfer_resp = requests.post(
                        upload_url,
                        data=transfer_payload,
                        files={"video_file_chunk": ("chunk", chunk_data, "application/octet-stream")},
                        timeout=120,
                    )
                    transfer_resp.raise_for_status()
                    transfer_data = transfer_resp.json()

                    if "error" in transfer_data:
                        raise SocialPublishingError(
                            f"Échec transfer chunk à offset {start_offset} : "
                            f"{transfer_data['error'].get('message')}",
                            "Facebook",
                        )

                    start_offset = int(transfer_data.get("start_offset", end_offset))
                    end_offset = int(
                        transfer_data.get("end_offset", min(start_offset + CHUNK_SIZE_BYTES, file_size))
                    )

                    logger.debug(
                        "Chunk uploadé — prochain offset : %d / %d", start_offset, file_size
                    )

            # --- Étape 3 : Finish ---
            finish_payload = {
                "upload_phase": "finish",
                "upload_session_id": upload_session_id,
                "access_token": access_token,
                "title": title,
                "description": description,
            }
            finish_resp = requests.post(
                upload_url, data=finish_payload, timeout=60
            )
            finish_resp.raise_for_status()
            finish_data = finish_resp.json()

            if "error" in finish_data:
                raise SocialPublishingError(
                    f"Échec finish upload : {finish_data['error'].get('message')}",
                    "Facebook",
                )

            video_id = finish_data.get("video_id", "")
            post_id = finish_data.get("id", "")

            logger.info(
                "Vidéo publiée sur la Page Facebook %s — video_id=%s",
                page_id,
                video_id,
            )

            return {
                "status": "success",
                "video_id": video_id,
                "post_id": post_id,
                "platform_post_id": post_id or video_id,
            }

        except SocialPublishingError:
            raise
        except requests.exceptions.RequestException as exc:
            raise SocialPublishingError(str(exc), "Facebook") from exc
