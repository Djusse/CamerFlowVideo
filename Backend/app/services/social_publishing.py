"""
Services de publication sur les réseaux sociaux
Implémentation des APIs TikTok, LinkedIn, YouTube
"""

import os
import io
import json
import math
import asyncio
import logging
import tempfile
import requests
from typing import Dict, Any, Optional, List
from abc import ABC, abstractmethod
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session

from app.services.oauth_service import oauth_manager
from app.models.social_oauth import SocialOAuthConnection, SocialPost
from app.models.video_version import VideoVersion
from app.core.config import settings

logger = logging.getLogger(__name__)


class AccessTokenRejected(Exception):
    """Jeton d'accès refusé par la plateforme, alors qu'un refresh peut le corriger.

    Distinct d'une erreur métier (quota, permissions, format) : seul ce cas
    justifie de renouveler le jeton puis de rejouer l'appel une fois.
    """


class SocialPublisher(ABC):
    """Classe de base pour les publishers sociaux"""
    
    def __init__(self, provider_name: str):
        self.provider_name = provider_name
    
    @abstractmethod
    async def publish_video(
        self, 
        connection: SocialOAuthConnection,
        video_version: VideoVersion,
        post_data: Dict[str, Any],
        db: Session
    ) -> SocialPost:
        """Publier une vidéo sur la plateforme"""
        pass
    
    @abstractmethod
    async def check_post_status(self, post: SocialPost, db: Session) -> Dict[str, Any]:
        """Vérifier le statut d'une publication"""
        pass
    
    # Marge de sécurité appliquée avant l'expiration annoncée d'un jeton. Les
    # access tokens ne vivent qu'une heure : sans marge, un upload résumable
    # démarré juste avant l'échéance se terminait en 401 au milieu des chunks.
    ACCESS_TOKEN_SAFETY_MARGIN = timedelta(minutes=10)

    # Marqueurs d'un refresh token réellement inutilisable (révocation, retrait
    # d'accès côté fournisseur). Ces cas exigent une reconnexion manuelle ;
    # tout autre échec (réseau, 5xx, 429) est transitoire et ne doit jamais
    # condamner la connexion.
    PERMANENT_REFRESH_ERRORS = (
        "invalid_grant",
        "invalid_client",
        "unauthorized_client",
        "expired or revoked",
        "access_denied",
        "revoked",
    )

    @classmethod
    def _is_permanent_refresh_error(cls, exc: Exception) -> bool:
        """Distingue une révocation définitive d'une panne temporaire."""
        message = str(exc).lower()
        if any(marker in message for marker in cls.PERMANENT_REFRESH_ERRORS):
            return True

        status = getattr(getattr(exc, "response", None), "status_code", None)
        return status in (400, 401)

    async def _refresh_access_token(
        self,
        connection: SocialOAuthConnection,
        db: Optional[Session],
        *,
        reason: str,
    ) -> str:
        """Échange le refresh token contre un nouvel access token.

        Le refresh token Google reste valable jusqu'à révocation (plusieurs
        mois) alors que l'access token expire en une heure : le renouveler
        prolonge donc la connexion sans reconnexion de l'utilisateur.
        """
        if not connection.refresh_token_cipher:
            raise Exception(
                f"Connexion {self.provider_name} sans refresh token — "
                "reconnectez le compte pour autoriser le renouvellement automatique"
            )

        if not db:
            raise Exception("Token expiré - Veuillez vous reconnecter à la plateforme")

        refresh_token = oauth_manager.decrypt_token(connection.refresh_token_cipher)
        provider = oauth_manager.get_provider(self.provider_name)

        try:
            token_data = await provider.refresh_token(refresh_token)
        except Exception as e:
            logger.error(
                f"Échec du rafraîchissement du token {self.provider_name}: {e}"
            )
            # Ne marquer EXPIRED que sur un refus définitif : ce statut sort la
            # connexion du filtre de publication et la rendait impossible à
            # réparer automatiquement, pour une simple coupure réseau.
            if self._is_permanent_refresh_error(e):
                connection.connection_status = "EXPIRED"
                db.commit()
            raise Exception(f"Token expiré et rafraîchissement échoué: {e}")

        connection.access_token_cipher = oauth_manager.encrypt_token(
            token_data["access_token"]
        )
        if "refresh_token" in token_data:
            connection.refresh_token_cipher = oauth_manager.encrypt_token(
                token_data["refresh_token"]
            )
        if "expires_in" in token_data:
            connection.token_expires_at = datetime.now(timezone.utc) + timedelta(
                seconds=token_data["expires_in"]
            )
        connection.connection_status = "CONNECTED"
        db.commit()
        db.refresh(connection)

        logger.info(
            "Token %s rafraîchi avec succès pour user %s (%s)",
            self.provider_name,
            connection.user_id,
            reason,
        )
        return token_data["access_token"]

    async def get_access_token(
        self,
        connection: SocialOAuthConnection,
        db: Session = None,
        *,
        force_refresh: bool = False,
    ) -> str:
        """Récupérer et rafraîchir si nécessaire le token d'accès.

        ``force_refresh`` court-circuite la vérification d'horodatage : il est
        utilisé lorsqu'un 401 vient de prouver que le jeton n'est plus accepté
        alors que son échéance annoncée est encore dans le futur (horloge
        décalée, révocation anticipée).
        """
        now_utc = datetime.now(timezone.utc)

        # Rendre token_expires_at timezone-aware si nécessaire
        token_expires_at = connection.token_expires_at
        if token_expires_at and token_expires_at.tzinfo is None:
            token_expires_at = token_expires_at.replace(tzinfo=timezone.utc)

        if force_refresh or (
            token_expires_at
            and token_expires_at < (now_utc + self.ACCESS_TOKEN_SAFETY_MARGIN)
        ):
            return await self._refresh_access_token(
                connection, db, reason="expiration"
            )

        return oauth_manager.decrypt_token(connection.access_token_cipher)


class FacebookPublisher(SocialPublisher):
    """Adaptateur de publication Facebook vers le connecteur Graph existant."""

    def __init__(self):
        super().__init__("facebook")
        from app.connectors.social.facebook_connector import FacebookConnector

        self.connector = FacebookConnector()

    async def _resolve_page(
        self,
        connection: SocialOAuthConnection,
        access_token: str,
    ) -> tuple[Optional[str], Optional[str]]:
        """Détermine la Page cible et le jeton à utiliser pour publier.

        L'API Graph n'accepte pas l'identifiant de l'utilisateur comme cible
        d'upload vidéo. On tente donc de résoudre une Page administrée ; si la
        découverte échoue (permission ``pages_show_list`` absente par exemple),
        l'identifiant déjà enregistré est conservé pour ne pas casser une
        connexion antérieure valide.
        """
        candidate = (connection.provider_account_id or "").strip()
        try:
            resolved_id, resolved_token = await self.connector.resolve_page(
                access_token,
                preferred_page_id=candidate or None,
            )
        except Exception as exc:  # noqa: BLE001 — la publication reste prioritaire
            logger.warning("Résolution de la Page Facebook impossible : %s", exc)
            resolved_id, resolved_token = None, None

        if resolved_id:
            return resolved_id, resolved_token or access_token
        return (candidate or None), access_token

    def _store_page_token(
        self,
        connection: SocialOAuthConnection,
        page_token: str,
        db: Optional[Session],
    ) -> None:
        """Persiste le Page access token résolu, sans jamais bloquer l'upload."""
        if not db:
            return
        try:
            connection.access_token_cipher = oauth_manager.encrypt_token(page_token)
            db.add(connection)
            db.commit()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Enregistrement du token de Page Facebook impossible : %s", exc)
            db.rollback()

    async def publish_video(
        self,
        connection: SocialOAuthConnection,
        video_version: VideoVersion,
        post_data: Dict[str, Any],
        db: Session,
    ) -> SocialPost:
        access_token = await self.get_access_token(connection, db)

        # La cible réelle est une Page, jamais l'utilisateur qui a autorisé
        # l'application : ``POST /{user_id}/videos`` est rejeté par Graph.
        page_id, page_token = await self._resolve_page(connection, access_token)
        if not page_id:
            raise ValueError(
                "Aucune Page Facebook administrable n'est disponible pour ce "
                "compte. Rattachez une Page à l'application puis reconnectez "
                "Facebook."
            )
        if page_token and page_token != access_token:
            self._store_page_token(connection, page_token, db)

        video_data = await self._get_video_data(video_version)
        suffix = ".mp4"
        temp_path = None

        try:
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as handle:
                handle.write(video_data)
                temp_path = handle.name

            result = await self._run_upload(
                temp_path,
                page_id,
                page_token or access_token,
                post_data,
            )
            post_id = result.get("platform_post_id") or result.get("post_id") or result.get("video_id")
            if not post_id:
                raise ValueError("Facebook n'a pas retourné d'identifiant de publication")

            now = datetime.now(timezone.utc)
            return SocialPost(
                user_id=connection.user_id,
                video_version_id=video_version.id,
                project_id=video_version.project_id,
                provider_name=self.provider_name,
                post_id=str(post_id),
                post_url=f"https://www.facebook.com/{post_id}",
                status="published",
                title=post_data.get("title", ""),
                description=post_data.get("description", ""),
                privacy_level=post_data.get("privacy_level", "PUBLIC_TO_EVERYONE"),
                scheduled_at=post_data.get("scheduled_at"),
                published_at=now,
                created_at=now,
            )
        finally:
            if temp_path:
                try:
                    os.unlink(temp_path)
                except OSError:
                    logger.warning("Impossible de supprimer le fichier temporaire Facebook")

    async def _run_upload(
        self,
        video_path: str,
        page_id: str,
        access_token: str,
        post_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        # Le connecteur historique est synchrone ; son exécution est isolée dans
        # un thread afin de ne pas bloquer la boucle asyncio de FastAPI.
        import asyncio

        def upload() -> Dict[str, Any]:
            return asyncio.run(
                self.connector.upload_video(
                    video_path=video_path,
                    title=post_data.get("title", ""),
                    description=post_data.get("description", ""),
                    access_token=access_token,
                    page_id=page_id,
                )
            )

        return await asyncio.to_thread(upload)

    async def _get_video_data(self, video_version: VideoVersion) -> bytes:
        if video_version.data:
            return bytes(video_version.data)
        if not video_version.video_url:
            raise ValueError("Données vidéo indisponibles pour Facebook")

        # L'URL enregistrée peut être périmée ou mal formée (bucket dupliqué,
        # dossier de rendu au lieu du fichier). Facebook télécharge directement
        # l'URL : sans réparation, l'upload échoue sur un objet inexistant.
        from app.services.storage_service import storage_service

        video_url = await storage_service.get_verified_public_video_url(
            video_version.video_url
        )
        response = await self._download_video(video_url)
        return response

    async def _download_video(self, video_url: str) -> bytes:
        import asyncio

        def download() -> bytes:
            response = requests.get(video_url, timeout=120)
            response.raise_for_status()
            return response.content

        return await asyncio.to_thread(download)

    async def check_post_status(self, post: SocialPost, db: Session) -> Dict[str, Any]:
        return {"status": post.status, "post_id": post.post_id, "post_url": post.post_url}


class TikTokPublisher(SocialPublisher):
    """Publisher pour TikTok Content Posting API v2
    
    Supporte deux modes de transfert vidéo :
    - PULL_FROM_URL : TikTok récupère la vidéo depuis une URL publique vérifiée
    - FILE_UPLOAD : Upload direct par chunks vers les serveurs TikTok
    
    Limitations API :
    - 6 requêtes/min par access_token sur /video/init/
    - Clients non-audités : contenu forcé en privé, max 5 utilisateurs/jour
    - upload_url valide 1 heure après émission
    """
    
    # Taille max d'un chunk pour FILE_UPLOAD (10 MB)
    DEFAULT_CHUNK_SIZE = 10 * 1024 * 1024  # 10 MB
    # Taille max d'une vidéo TikTok (4 GB)
    MAX_VIDEO_SIZE = 4 * 1024 * 1024 * 1024  # 4 GB
    
    def __init__(self):
        super().__init__("tiktok")
        self.base_url = "https://open.tiktokapis.com/v2"
    
    async def publish_video(
        self, 
        connection: SocialOAuthConnection,
        video_version: VideoVersion,
        post_data: Dict[str, Any],
        db: Session
    ) -> SocialPost:
        """Publier une vidéo sur TikTok en mode Direct Post
        
        Workflow complet :
        1. Récupérer et valider le token d'accès
        2. Vérifier les infos et permissions du créateur
        3. Valider le privacy_level choisi
        4. Initialiser la publication (PULL_FROM_URL ou FILE_UPLOAD) 
        5. Si FILE_UPLOAD : uploader la vidéo par chunks
        6. Sauvegarder le post en base pour suivi
        """
        
        access_token = await self.get_access_token(connection, db)
        
        # 1. Vérifier les infos du créateur et obtenir les options disponibles
        creator_info = await self._check_creator_info(access_token)
        logger.info(f"TikTok creator info: {creator_info.get('creator_username', 'N/A')}")
        
        # 2. Valider et ajuster le privacy_level
        requested_privacy = post_data.get("privacy_level", "PUBLIC_TO_EVERYONE")
        available_options = creator_info.get("privacy_level_options", ["PUBLIC_TO_EVERYONE"])
        
        if requested_privacy not in available_options:
            logger.warning(
                f"Privacy level '{requested_privacy}' non disponible pour ce créateur. "
                f"Options: {available_options}. Fallback vers PUBLIC_TO_EVERYONE."
            )
            # Fallback : utiliser PUBLIC_TO_EVERYONE
            privacy_level = "PUBLIC_TO_EVERYONE"
        else:
            privacy_level = requested_privacy
        
        # 3. Déterminer le mode de transfert vidéo
        video_url = video_version.video_url
        source_mode = post_data.get("source_mode", "PULL_FROM_URL")
        
        # 4. Initialiser la publication
        init_response = await self._init_post(
            access_token=access_token,
            video_url=video_url if source_mode == "PULL_FROM_URL" else None,
            video_size=post_data.get("video_size") if source_mode == "FILE_UPLOAD" else None,
            title=post_data.get("title", ""),
            privacy_level=privacy_level,
            disable_duet=creator_info.get("duet_disabled", False),
            disable_stitch=creator_info.get("stitch_disabled", False),
            disable_comment=creator_info.get("comment_disabled", False),
            is_aigc=post_data.get("is_aigc", True),  # Contenu généré par IA par défaut
            video_cover_timestamp_ms=post_data.get("video_cover_timestamp_ms", 1000),
            source_mode=source_mode
        )
        
        publish_id = init_response.get("publish_id")
        upload_url = init_response.get("upload_url")  # Seulement pour FILE_UPLOAD
        
        if not publish_id:
            error_info = init_response.get("error", {})
            raise Exception(
                f"Échec d'initialisation TikTok: {error_info.get('code', 'unknown')} - "
                f"{error_info.get('message', 'Pas de publish_id retourné')}"
            )
        
        # 5. Si FILE_UPLOAD, uploader la vidéo
        if source_mode == "FILE_UPLOAD" and upload_url:
            video_data = post_data.get("video_data")  # bytes de la vidéo
            if video_data:
                await self._upload_video_file(
                    upload_url=upload_url,
                    video_data=video_data,
                    video_size=len(video_data)
                )
            else:
                logger.warning("Mode FILE_UPLOAD sélectionné mais pas de video_data fourni")
        
        # 6. Créer l'enregistrement de post
        # Tronquer le titre pour la base de données (max 255 caractères)
        title = post_data.get("title", "")
        if len(title) > 255:
            title = title[:252] + "..."
            logger.warning(f"TikTok: titre tronqué à 255 caractères pour la base de données")

        post = SocialPost(
            user_id=connection.user_id,
            video_version_id=video_version.id,
            provider_name=self.provider_name,
            post_id=publish_id,
            status="processing",
            title=title,
            description=post_data.get("description", ""),
            privacy_level=privacy_level,
            scheduled_at=post_data.get("scheduled_at"),
            created_at=datetime.now(timezone.utc)
        )
        
        db.add(post)
        db.commit()
        db.refresh(post)
        
        logger.info(
            f"Publication TikTok initiée: publish_id={publish_id}, "
            f"mode={source_mode}, privacy={privacy_level}"
        )
        
        return post
    
    async def _check_creator_info(self, access_token: str) -> Dict[str, Any]:
        """Vérifier les infos et limites du créateur TikTok
        
        Retourne les informations du créateur incluant:
        - creator_avatar_url, creator_username, creator_nickname
        - privacy_level_options: options de visibilité disponibles
        - comment_disabled, duet_disabled, stitch_disabled
        - max_video_post_duration_sec: durée max de vidéo acceptée
        """
        url = f"{self.base_url}/post/publish/creator_info/query/"
        
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8"
        }
        
        try:
            response = requests.post(url, headers=headers)
            response.raise_for_status()
            
            result = response.json()
            
            # Vérifier les erreurs API
            error = result.get("error", {})
            if error.get("code") != "ok":
                raise Exception(
                    f"Erreur TikTok creator_info: {error.get('code')} - {error.get('message', '')}"
                )
            
            data = result.get("data", {})
            
            logger.info(
                f"TikTok Creator: {data.get('creator_username', 'N/A')}, "
                f"Privacy options: {data.get('privacy_level_options', [])}, "
                f"Max duration: {data.get('max_video_post_duration_sec', 'N/A')}s"
            )
            
            return data
            
        except requests.exceptions.HTTPError as e:
            logger.error(f"Erreur HTTP lors de la requête creator_info: {e}")
            if e.response.status_code == 401:
                raise Exception("Token TikTok invalide ou expiré")
            elif e.response.status_code == 429:
                raise Exception("Limite de taux TikTok atteinte. Réessayez dans quelques minutes.")
            raise
    
    async def _init_post(
        self, 
        access_token: str, 
        video_url: Optional[str] = None,
        video_size: Optional[int] = None,
        title: str = "",
        privacy_level: str = "PUBLIC_TO_EVERYONE",
        disable_duet: bool = False,
        disable_stitch: bool = False,
        disable_comment: bool = False,
        is_aigc: bool = True,
        video_cover_timestamp_ms: int = 1000,
        source_mode: str = "PULL_FROM_URL"
    ) -> Dict[str, Any]:
        """Initialiser la publication TikTok via /v2/post/publish/video/init/
        
        Args:
            access_token: Token d'accès OAuth
            video_url: URL publique de la vidéo (pour PULL_FROM_URL)
            video_size: Taille de la vidéo en bytes (pour FILE_UPLOAD)
            title: Titre/caption de la vidéo (max 2200 caractères UTF-16)
            privacy_level: Niveau de visibilité (SELF_ONLY, PUBLIC_TO_EVERYONE, etc.)
            disable_duet: Désactiver les duets
            disable_stitch: Désactiver les stitchs 
            disable_comment: Désactiver les commentaires
            is_aigc: Marquer comme contenu généré par IA
            video_cover_timestamp_ms: Timestamp de la miniature en ms
            source_mode: PULL_FROM_URL ou FILE_UPLOAD
        """
        url = f"{self.base_url}/post/publish/video/init/"
        
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8"
        }
        
        # Construire le titre (max 2200 caractères)
        if len(title) > 2200:
            title = title[:2197] + "..."
        
        payload = {
            "post_info": {
                "title": title,
                "privacy_level": privacy_level,
                "disable_duet": disable_duet,
                "disable_comment": disable_comment,
                "disable_stitch": disable_stitch,
                "video_cover_timestamp_ms": video_cover_timestamp_ms,
                "is_aigc": is_aigc  # Important : marquer le contenu IA
            },
            "source_info": {}
        }
        
        if source_mode == "PULL_FROM_URL":
            if not video_url:
                raise ValueError("video_url requis pour le mode PULL_FROM_URL")
            payload["source_info"] = {
                "source": "PULL_FROM_URL",
                "video_url": video_url
            }
        elif source_mode == "FILE_UPLOAD":
            if not video_size:
                raise ValueError("video_size requis pour le mode FILE_UPLOAD")
            if video_size > self.MAX_VIDEO_SIZE:
                raise ValueError(f"Vidéo trop volumineuse: {video_size} bytes (max: {self.MAX_VIDEO_SIZE})")
            
            chunk_size = min(self.DEFAULT_CHUNK_SIZE, video_size)
            total_chunks = math.ceil(video_size / chunk_size)
            
            payload["source_info"] = {
                "source": "FILE_UPLOAD",
                "video_size": video_size,
                "chunk_size": chunk_size,
                "total_chunk_count": total_chunks
            }
        else:
            raise ValueError(f"Mode source non supporté: {source_mode}")
        
        logger.info(f"TikTok init post: mode={source_mode}, privacy={privacy_level}, is_aigc={is_aigc}")
        
        try:
            response = requests.post(url, headers=headers, json=payload)
            
            # Gérer les erreurs spécifiques TikTok
            if response.status_code != 200:
                error_body = response.json() if response.content else {}
                error_info = error_body.get("error", {})
                error_code = error_info.get("code", "unknown")
                error_msg = error_info.get("message", "")
                
                error_messages = {
                    "spam_risk_too_many_posts": "Limite quotidienne de publications atteinte pour cet utilisateur.",
                    "spam_risk_user_banned_from_posting": "L'utilisateur est banni de la publication.",
                    "reached_active_user_cap": "Limite quotidienne d'utilisateurs actifs atteinte pour l'application.",
                    "unaudited_client_can_only_post_to_private_accounts": 
                        "Client non-audité : seuls les posts privés sont autorisés. "
                        "Votre vidéo sera publiée en mode privé.",
                    "url_ownership_unverified": 
                        "URL non vérifiée. Vous devez vérifier la propriété de votre domaine pour utiliser PULL_FROM_URL.",
                    "privacy_level_option_mismatch": 
                        "Le niveau de confidentialité ne correspond pas aux options disponibles pour ce compte.",
                    "access_token_invalid": "Token d'accès invalide ou expiré. Veuillez vous reconnecter.",
                    "scope_not_authorized": "Le scope video.publish n'est pas autorisé pour ce token.",
                    "rate_limit_exceeded": "Limite de taux dépassée. Veuillez patienter avant de réessayer."
                }
                
                readable_error = error_messages.get(error_code, f"{error_code}: {error_msg}")
                logger.error(f"TikTok init error: {error_code} - {error_msg} (log_id: {error_info.get('logid', 'N/A')})")
                raise Exception(f"TikTok: {readable_error}")
            
            result = response.json()
            data = result.get("data", {})
            
            logger.info(f"TikTok init success: publish_id={data.get('publish_id', 'N/A')}")
            
            return data
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Erreur réseau lors de l'init TikTok: {e}")
            raise Exception(f"Erreur réseau TikTok: {e}")
    
    async def _upload_video_file(
        self,
        upload_url: str,
        video_data: bytes,
        video_size: int
    ) -> None:
        """Uploader une vidéo par chunks vers les serveurs TikTok
        
        Utilise l'upload_url retourné par /video/init/ avec FILE_UPLOAD.
        L'upload se fait via PUT avec les headers Content-Range et Content-Type.
        
        L'upload_url est valide pendant 1 heure après émission.
        """
        chunk_size = min(self.DEFAULT_CHUNK_SIZE, video_size)
        total_chunks = math.ceil(video_size / chunk_size)
        
        logger.info(
            f"Upload TikTok: {video_size} bytes, {total_chunks} chunks de {chunk_size} bytes"
        )
        
        for chunk_index in range(total_chunks):
            start_byte = chunk_index * chunk_size
            end_byte = min(start_byte + chunk_size, video_size) - 1
            chunk_data = video_data[start_byte:end_byte + 1]
            
            headers = {
                "Content-Range": f"bytes {start_byte}-{end_byte}/{video_size}",
                "Content-Length": str(len(chunk_data)),
                "Content-Type": "video/mp4"
            }
            
            try:
                response = requests.put(
                    upload_url,
                    headers=headers,
                    data=chunk_data
                )
                
                if response.status_code not in [200, 201, 206]:
                    logger.error(
                        f"Échec upload chunk {chunk_index + 1}/{total_chunks}: "
                        f"HTTP {response.status_code} - {response.text}"
                    )
                    raise Exception(
                        f"Échec d'upload du chunk {chunk_index + 1}/{total_chunks}: "
                        f"HTTP {response.status_code}"
                    )
                
                logger.info(
                    f"Chunk {chunk_index + 1}/{total_chunks} uploadé: "
                    f"bytes {start_byte}-{end_byte}/{video_size}"
                )
                
            except requests.exceptions.RequestException as e:
                logger.error(f"Erreur réseau upload chunk {chunk_index + 1}: {e}")
                raise Exception(f"Erreur réseau lors de l'upload: {e}")
        
        logger.info(f"Upload TikTok terminé: {total_chunks} chunks envoyés")
    
    async def check_post_status(self, post: SocialPost, db: Session) -> Dict[str, Any]:
        """Vérifier le statut de publication TikTok via /post/publish/status/fetch/
        
        Statuts possibles retournés par TikTok:
        - PROCESSING_UPLOAD: La vidéo est en cours d'upload
        - PROCESSING_DOWNLOAD: TikTok télécharge la vidéo (PULL_FROM_URL)
        - SEND_TO_USER_INBOX: La vidéo a été envoyée dans la boîte de réception du créateur
        - PUBLISH_COMPLETE: La publication est terminée avec succès
        - FAILED: La publication a échoué
        """
        if not post.post_id:
            return {"status": "failed", "error": "Pas de publish_id"}
        
        # Ne pas re-vérifier si déjà terminé
        if post.status in ["published", "failed"]:
            return {
                "status": post.status,
                "post_url": post.post_url,
                "error": post.error_message
            }
        
        connection = db.query(SocialOAuthConnection).filter(
            SocialOAuthConnection.user_id == post.user_id,
            SocialOAuthConnection.provider_name == self.provider_name
        ).first()
        
        if not connection:
            return {"status": "failed", "error": "Connexion TikTok non trouvée"}
        
        try:
            access_token = await self.get_access_token(connection, db)
        except Exception as e:
            return {"status": "failed", "error": f"Token invalide: {e}"}
        
        url = f"{self.base_url}/post/publish/status/fetch/"
        
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8"
        }
        
        payload = {"publish_id": post.post_id}
        
        try:
            response = requests.post(url, headers=headers, json=payload)
            response.raise_for_status()
            
            result = response.json()
            error = result.get("error", {})
            
            if error.get("code") != "ok":
                logger.warning(
                    f"TikTok status check error: {error.get('code')} - {error.get('message', '')}"
                )
            
            data = result.get("data", {})
            status = data.get("status", "PROCESSING_UPLOAD")
            
            # Mapper les statuts TikTok vers nos statuts internes
            if status == "PUBLISH_COMPLETE":
                post.status = "published"
                post.published_at = datetime.now(timezone.utc)
                post.post_url = data.get("share_url", "")
                logger.info(f"TikTok publication réussie: {post.post_url}")
            elif status == "FAILED":
                fail_reason = data.get("fail_reason", "Raison inconnue")
                post.status = "failed"
                post.error_message = f"Échec de publication TikTok: {fail_reason}"
                logger.error(f"TikTok publication échouée: {fail_reason}")
            elif status in ["PROCESSING_UPLOAD", "PROCESSING_DOWNLOAD", "SEND_TO_USER_INBOX"]:
                post.status = "processing"
                logger.info(f"TikTok publication en cours: {status}")
            
            db.commit()
            
            return {
                "status": post.status,
                "tiktok_status": status,  # Statut brut TikTok
                "post_url": post.post_url,
                "error": post.error_message
            }
            
        except requests.exceptions.HTTPError as e:
            logger.error(f"Erreur HTTP status check: {e}")
            if e.response.status_code == 401:
                post.error_message = "Token expiré lors de la vérification du statut"
            else:
                post.error_message = f"Erreur HTTP: {e.response.status_code}"
            db.commit()
            return {"status": "processing", "error": post.error_message}
            
        except Exception as e:
            logger.error(f"Erreur lors du status check TikTok: {e}")
            # Ne pas marquer comme failed pour des erreurs réseau transitoires
            return {"status": "processing", "error": str(e)}
    
    async def get_creator_info(self, connection: SocialOAuthConnection, db: Session) -> Dict[str, Any]:
        """Endpoint public pour récupérer les infos du créateur TikTok
        
        Utilisé par le frontend pour afficher les options de privacy
        et les limitations du créateur avant la publication.
        """
        access_token = await self.get_access_token(connection, db)
        return await self._check_creator_info(access_token)


class LinkedInPublisher(SocialPublisher):
    """Publisher pour LinkedIn Share on LinkedIn"""
    
    def __init__(self):
        super().__init__("linkedin")
        self.base_url = "https://api.linkedin.com/rest"
        # Import du service vidéo LinkedIn
        from app.services.linkedin_video_service import linkedin_video_service
        self.video_service = linkedin_video_service
    
    async def publish_video(
        self, 
        connection: SocialOAuthConnection,
        video_version: VideoVersion,
        post_data: Dict[str, Any],
        db: Session
    ) -> SocialPost:
        """Publier une vidéo sur LinkedIn en utilisant le service vidéo dédié"""
        
        try:
            # Utiliser le service vidéo dédié pour le workflow complet
            result = await self.video_service.complete_video_publish_workflow(
                connection=connection,
                video_version=video_version,
                title=post_data.get("title", ""),
                description=post_data.get("description", ""),
                db=db
            )
            
            if not result["success"]:
                raise Exception(f"Erreur publication LinkedIn: {result.get('error')}")
            
            # Créer l'enregistrement de post
            # Tronquer le titre pour la base de données (max 255 caractères)
            title = post_data.get("title", "")
            if len(title) > 255:
                title = title[:252] + "..."
                logger.warning(f"LinkedIn: titre tronqué à 255 caractères pour la base de données")

            post = SocialPost(
                user_id=connection.user_id,
                video_version_id=video_version.id,
                provider_name=self.provider_name,
                post_id=result.get("post_id"),
                post_url=result.get("permalink", ""),
                status="published",
                title=title,
                description=post_data.get("description", ""),
                published_at=datetime.now(timezone.utc)
            )
            
            db.add(post)
            db.commit()
            db.refresh(post)
            
            logger.info(f"LinkedIn: Post créé avec succès - ID: {post.post_id}")
            return post
            
        except Exception as e:
            logger.error(f"LinkedIn: Erreur publication vidéo: {e}")
            raise
    
    async def publish_text_post(
        self,
        connection: SocialOAuthConnection,
        text: str,
        db: Session,
    ) -> Dict[str, Any]:
        """Publie un post LinkedIn purement textuel (message sans média).

        Les publications de type ``message_linkedin`` du Pipeline V2 n'ont pas
        de vidéo : elles utilisent l'API UGC avec ``shareMediaCategory=NONE``.
        L'auteur est l'identifiant de compte mémorisé lors de l'OAuth.
        """
        access_token = await self.get_access_token(connection, db)

        payload = {
            "author": f"urn:li:person:{connection.provider_account_id}",
            "lifecycleState": "PUBLISHED",
            "specificContent": {
                "com.linkedin.ugc.ShareContent": {
                    "shareCommentary": {"text": text},
                    "shareMediaCategory": "NONE",
                }
            },
            "visibility": {
                "com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"
            },
        }
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "X-Restli-Protocol-Version": "2.0.0",
        }

        response = await asyncio.to_thread(
            requests.post,
            "https://api.linkedin.com/v2/ugcPosts",
            headers=headers,
            json=payload,
            timeout=30,
        )
        response.raise_for_status()

        # LinkedIn renvoie l'URN du post dans l'en-tête, le corps peut être vide.
        post_id = response.headers.get("x-restli-id") or (response.json() or {}).get("id")
        if not post_id:
            raise ValueError("LinkedIn n'a pas renvoyé d'identifiant de publication")

        logger.info("LinkedIn : message texte publié — urn=%s", post_id)
        return {"post_id": post_id}

    async def _initialize_video_upload(self, access_token: str, video_size: int) -> str:
        """Initialiser l'upload vidéo LinkedIn"""
        url = f"{self.base_url}/videos"
        
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "X-Restli-Protocol-Version": "2.0.0"
        }
        
        payload = {
            "initializeUploadRequest": {
                "owner": f"urn:li:person:{self._get_person_id(access_token)}",
                "fileSizeBytes": video_size,
                "uploadCaptions": False,
                "uploadThumbnail": False
            }
        }
        
        response = requests.post(url, headers=headers, json=payload)
        response.raise_for_status()
        
        data = response.json()
        return data.get("value", "")
    
    async def _upload_video_chunks(self, access_token: str, video_urn: str, video_version: VideoVersion):
        """Upload des chunks vidéo (simulation)"""
        # TODO: Implémenter l'upload multipart réel avec ETags
        # Pour l'instant, on simule que l'upload réussit
        pass
    
    async def _finalize_video_upload(self, access_token: str, video_urn: str):
        """Finaliser l'upload vidéo"""
        url = f"{self.base_url}/videos"
        
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "X-Restli-Protocol-Version": "2.0.0"
        }
        
        payload = {
            "finalizeUploadRequest": {
                "video": video_urn,
                "uploadedPartIds": []  # TODO: Ajouter les ETags réels
            }
        }
        
        response = requests.post(url, headers=headers, json=payload)
        response.raise_for_status()
    
    async def _create_post(self, access_token: str, video_urn: str, text: str) -> Dict[str, Any]:
        """Créer le post LinkedIn avec vidéo"""
        url = f"{self.base_url}/posts"
        
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "X-Restli-Protocol-Version": "2.0.0"
        }
        
        payload = {
            "author": f"urn:li:person:{self._get_person_id(access_token)}",
            "commentary": text,
            "media": [
                {
                    "media": video_urn,
                    "title": "",
                    "description": ""
                }
            ],
            "visibility": "PUBLIC",
            "distribution": {
                "feedDistribution": "MAIN_FEED",
                "targetEntities": [],
                "thirdPartyDistributionChannels": []
            },
            "lifecycleState": "PUBLISHED",
            "isReshareDisabled": False
        }
        
        response = requests.post(url, headers=headers, json=payload)
        response.raise_for_status()
        
        return response.json()
    
    def _get_person_id(self, access_token: str) -> str:
        """Récupérer l'ID de la personne LinkedIn"""
        # TODO: Implémenter la récupération de l'ID personne
        # Pour l'instant, retourner un placeholder
        return "123456789"
    
    def _get_video_size(self, video_version: VideoVersion) -> int:
        """Récupérer la taille de la vidéo"""
        # TODO: Récupérer la taille réelle depuis le stockage
        # Pour l'instant, retourner une taille par défaut
        return 50000000  # 50MB
    
    async def check_post_status(self, post: SocialPost, db: Session) -> Dict[str, Any]:
        """LinkedIn publie immédiatement, pas de suivi nécessaire"""
        return {
            "status": "published",
            "post_url": post.post_url
        }


class YouTubePublisher(SocialPublisher):
    """Publisher pour YouTube Data API v3
    
    Implémente :
    - Upload résumable (resumable upload) via l'API REST YouTube
    - Publication immédiate (public / unlisted / private)
    - Publication planifiée : privacyStatus=private + publishAt (ISO 8601)
    - Vérification du statut réel de traitement via videos.list
    
    Quotas (à partir de déc. 2025) :
    - videos.insert  ≈ 100 unités  (anciennement 1 600)
    - Quota par défaut : 10 000 unités/jour
    - ≈ 100 uploads/jour si seule opération

    Contrainte importante :
    - Les projets non-vérifiés voient leurs vidéos forcées en private
      peu importe privacy_level demandé. L'upload réussit mais la vidéo
      reste privée jusqu'à audit Google.
    """

    # Taille de chunk par défaut pour l'upload résumable (8 MB, multiple de 256 KB)
    DEFAULT_CHUNK_SIZE = 8 * 1024 * 1024   # 8 MB
    # Endpoint upload résumable
    UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
    # Endpoint API standard (lecture/mise à jour)
    API_URL = "https://www.googleapis.com/youtube/v3"

    # Le reste de l'application utilise la nomenclature TikTok
    # (``PUBLIC_TO_EVERYONE``, ``SELF_ONLY``). YouTube n'accepte que
    # ``public`` / ``private`` / ``unlisted`` : sans correspondance, chaque
    # publication du Pipeline V2 déclenchait un avertissement et retombait
    # silencieusement sur « public », y compris pour un contenu destiné à
    # rester privé.
    PRIVACY_ALIASES = {
        "public": "public",
        "public_to_everyone": "public",
        "private": "private",
        "self_only": "private",
        "unlisted": "unlisted",
    }

    def __init__(self):
        super().__init__("youtube")

    @classmethod
    def _normalize_privacy(cls, requested: Optional[str]) -> str:
        """Traduit une visibilité applicative en valeur acceptée par YouTube."""
        normalized = (requested or "").strip().lower()
        translated = cls.PRIVACY_ALIASES.get(normalized)
        if translated:
            return translated

        logger.warning(
            "YouTube: privacy_level=%r invalide, repli sur 'public'.", requested
        )
        return "public"

    async def _load_video_bytes(self, video_version: VideoVersion) -> tuple[bytes, int]:
        """Fournit les octets du média à envoyer à YouTube.

        Contrairement à TikTok (PULL_FROM_URL), YouTube reçoit le média via PUT :
        aucune URL publiquement accessible n'est nécessaire. Lire directement
        dans le stockage supprime la dépendance à une URL présignée, qui devient
        invalide lorsque le rendu précède la publication de plusieurs heures ou
        jours — cas courant en mode Excel avec publication planifiée.
        """
        from app.services.storage_service import storage_service

        if video_version.data:
            data = bytes(video_version.data)
            logger.info("YouTube: média lu depuis la base (%d bytes)", len(data))
            return data, len(data)

        if not video_version.video_url:
            raise ValueError("La version vidéo n'a pas d'URL — vidéo non générée")

        # 1. Lecture directe du stockage : cache local, MySQL puis MinIO/R2.
        stored = await asyncio.to_thread(
            storage_service.get_video_bytes, video_version.video_url
        )
        if stored:
            logger.info("YouTube: média lu depuis le stockage (%d bytes)", len(stored))
            return stored, len(stored)

        # 2. Repli HTTP : une URL périmée ou mal formée est reconstruite depuis
        #    la référence de stockage avant d'être téléchargée.
        video_url = await storage_service.get_verified_public_video_url(
            video_version.video_url
        )
        logger.info("YouTube: téléchargement du média depuis %s", video_url)
        try:
            response = await asyncio.to_thread(
                lambda: requests.get(video_url, stream=True, timeout=120)
            )
            response.raise_for_status()
            data = response.content
        except requests.exceptions.RequestException as exc:
            raise Exception(
                f"Impossible de télécharger la vidéo pour l'upload YouTube: {exc}"
            )

        return data, len(data)

    # ─────────────────────────── publish_video ────────────────────────────

    async def publish_video(
        self,
        connection: SocialOAuthConnection,
        video_version: VideoVersion,
        post_data: Dict[str, Any],
        db: Session,
    ) -> SocialPost:
        """Publier une vidéo sur YouTube.

        Workflow :
        1. Vérifier la connexion (jeton récupéré ou renouvelé si nécessaire)
        2. Construire les métadonnées (snippet + status)
        3. Lire la vidéo depuis le stockage (sans URL présignée expirante)
        4. Renouveler le jeton puis upload résumable vers YouTube
        5. Sauvegarder + retourner le SocialPost

        Une connexion dont l'access token est expiré mais dont le refresh token
        reste valide est réparée automatiquement : seul un refresh token révoqué
        impose une reconnexion manuelle.
        """
        access_token = await self.get_access_token(connection, db)

        # ── 1. Construire les métadonnées ────────────────────────────────
        snippet = {
            "title":       (post_data.get("title") or "")[:100],     # max 100 chars
            "description": (post_data.get("description") or "")[:5000],
            "categoryId":  post_data.get("category_id", "22"),        # 22 = People & Blogs
        }

        scheduled_at: Optional[datetime] = post_data.get("scheduled_at")
        requested_privacy = self._normalize_privacy(post_data.get("privacy_level"))

        if scheduled_at:
            # YouTube exige privacyStatus=private pour une publication planifiée
            # publishAt doit être dans le futur (sinon publication immédiate)
            publish_at_iso = scheduled_at.astimezone(timezone.utc).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            )
            status_body = {
                "privacyStatus": "private",
                "publishAt": publish_at_iso,
                "selfDeclaredMadeForKids": False,
            }
        else:
            status_body = {
                "privacyStatus": requested_privacy,
                "selfDeclaredMadeForKids": False,
            }

        metadata = {"snippet": snippet, "status": status_body}

        # ── 2. Obtenir les octets du média ───────────────────────────────
        video_bytes, video_size = await self._load_video_bytes(video_version)

        logger.info(
            f"YouTube: média prêt ({video_size} bytes), début de l'upload résumable"
        )

        # ── 3. Upload résumable ──────────────────────────────────────────
        # Le jeton est renouvelé avant d'engager le transfert : une vidéo peut
        # peser plusieurs centaines de Mo et un jeton d'une heure expirerait en
        # plein milieu des chunks. En mode Excel, la lecture du média depuis le
        # stockage ajoute encore quelques secondes avant le premier envoi.
        access_token = await self.get_access_token(connection, db, force_refresh=True)

        try:
            video_id = await self._resumable_upload(
                access_token=access_token,
                metadata=metadata,
                video_bytes=video_bytes,
                video_size=video_size,
            )
        except AccessTokenRejected:
            # Le 401 peut survenir malgré une échéance annoncée encore valide
            # (horloge décalée, révocation anticipée). Un second essai avec un
            # jeton fraîchement émis évite d'imposer une reconnexion manuelle.
            logger.warning(
                "YouTube: jeton refusé pendant l'upload — renouvellement puis nouvel essai"
            )
            refreshed_token = await self._refresh_access_token(
                connection, db, reason="401 pendant l'upload"
            )
            video_id = await self._resumable_upload(
                access_token=refreshed_token,
                metadata=metadata,
                video_bytes=video_bytes,
                video_size=video_size,
            )

        # ── 4. Sauvegarder en base ───────────────────────────────────────
        effective_privacy = "private" if scheduled_at else requested_privacy
        post_status = "scheduled" if scheduled_at else "published"

        # Tronquer le titre pour la base de données (max 255 caractères)
        title = post_data.get("title", "")
        if len(title) > 255:
            title = title[:252] + "..."
            logger.warning(f"YouTube: titre tronqué à 255 caractères pour la base de données")

        post = SocialPost(
            user_id=connection.user_id,
            video_version_id=video_version.id,
            provider_name=self.provider_name,
            post_id=video_id,
            post_url=f"https://www.youtube.com/watch?v={video_id}",
            status=post_status,
            title=title,
            description=post_data.get("description", ""),
            privacy_level=effective_privacy,
            scheduled_at=scheduled_at,
            published_at=datetime.now(timezone.utc) if not scheduled_at else None,
        )

        db.add(post)
        db.commit()
        db.refresh(post)

        logger.info(
            f"YouTube: publication créée — video_id={video_id}, "
            f"privacy={effective_privacy}, status={post_status}"
        )
        return post

    # ─────────────────────────── upload résumable ─────────────────────────

    async def _resumable_upload(
        self,
        access_token: str,
        metadata: Dict[str, Any],
        video_bytes: bytes,
        video_size: int,
    ) -> str:
        """Upload résumable YouTube en deux phases.

        Phase 1 — Initier la session (POST) → obtenir upload_location
        Phase 2 — Envoyer la vidéo par chunks (PUT) → obtenir video_id

        Référence officielle :
        https://developers.google.com/youtube/v3/guides/uploading_a_video
        """
        import json as _json

        # ── Phase 1 : initier la session d'upload ────────────────────────
        init_headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "video/mp4",
            "X-Upload-Content-Length": str(video_size),
        }
        init_params = {
            "uploadType": "resumable",
            "part": "snippet,status",
        }

        try:
            init_response = requests.post(
                self.UPLOAD_URL,
                headers=init_headers,
                params=init_params,
                data=_json.dumps(metadata),
                timeout=30,
            )
        except requests.exceptions.RequestException as e:
            raise Exception(f"YouTube: échec de l'initiation d'upload: {e}")

        # Traiter les erreurs d'authentification / quota
        if init_response.status_code == 401:
            # Signal explicite : l'appelant peut renouveler le jeton et rejouer.
            raise AccessTokenRejected("YouTube: token d'accès invalide ou expiré")
        if init_response.status_code == 403:
            body = {}
            try:
                body = init_response.json()
            except Exception:
                pass
            reason = (
                body.get("error", {})
                    .get("errors", [{}])[0]
                    .get("reason", "unknown")
            )
            if reason == "quotaExceeded":
                raise Exception(
                    "YouTube: quota journalier dépassé (10 000 unités/jour). "
                    "Réessayez demain ou demandez un quota supplémentaire."
                )
            if reason == "uploadLimitExceeded":
                raise Exception(
                    "YouTube: limite d'upload journalière dépassée. "
                    "Vous avez atteint le nombre maximum de vidéos que vous pouvez uploader aujourd'hui. "
                    "Réessayez demain ou vérifiez votre compte YouTube."
                )
            raise Exception(f"YouTube: accès refusé (403) — raison: {reason}")

        if init_response.status_code not in (200, 201):
            raise Exception(
                f"YouTube: initiation d'upload échouée "
                f"(HTTP {init_response.status_code}): {init_response.text[:300]}"
            )

        upload_location = init_response.headers.get("Location")
        if not upload_location:
            raise Exception(
                "YouTube: header 'Location' absent de la réponse d'initiation"
            )

        logger.info(f"YouTube: session d'upload résumable initiée")

        # ── Phase 2 : envoyer la vidéo par chunks ───────────────────────
        chunk_size = self.DEFAULT_CHUNK_SIZE
        uploaded = 0
        final_response = None

        while uploaded < video_size:
            chunk_end = min(uploaded + chunk_size, video_size)
            chunk = video_bytes[uploaded:chunk_end]
            chunk_len = len(chunk)

            upload_headers = {
                "Authorization": f"Bearer {access_token}",
                "Content-Length": str(chunk_len),
                "Content-Range": f"bytes {uploaded}-{chunk_end - 1}/{video_size}",
                "Content-Type": "video/mp4",
            }

            try:
                chunk_response = requests.put(
                    upload_location,
                    headers=upload_headers,
                    data=chunk,
                    timeout=300,  # 5 min par chunk
                )
            except requests.exceptions.RequestException as e:
                raise Exception(
                    f"YouTube: erreur réseau lors de l'upload "
                    f"(bytes {uploaded}-{chunk_end - 1}): {e}"
                )

            if chunk_response.status_code == 401:
                # Un jeton expiré en cours de transfert est fréquent sur une
                # vidéo volumineuse : signalons-le pour un renouvellement ciblé
                # au lieu de laisser échouer le chunk comme une erreur HTTP.
                raise AccessTokenRejected(
                    "YouTube: token expiré pendant l'upload (HTTP 401)"
                )

            if chunk_response.status_code in (200, 201):
                # Upload terminé
                final_response = chunk_response
                break
            elif chunk_response.status_code == 308:
                # Chunk accepté, continuer
                range_header = chunk_response.headers.get("Range", "")
                if range_header:
                    # "bytes=0-8388607" → prochain byte = 8388608
                    uploaded = int(range_header.split("-")[1]) + 1
                else:
                    uploaded = chunk_end
                logger.info(
                    f"YouTube upload: {uploaded}/{video_size} bytes "
                    f"({100 * uploaded // video_size}%)"
                )
            else:
                raise Exception(
                    f"YouTube: upload chunk échoué "
                    f"(HTTP {chunk_response.status_code}): {chunk_response.text[:300]}"
                )

        if not final_response:
            raise Exception("YouTube: upload terminé sans réponse finale valide")

        # Extraire le video_id de la réponse JSON
        try:
            result = final_response.json()
            video_id = result.get("id")
            if not video_id:
                raise Exception(f"YouTube: video_id absent de la réponse: {result}")
        except Exception as e:
            raise Exception(f"YouTube: impossible de parser la réponse finale: {e}")

        logger.info(f"YouTube: upload résumable terminé — video_id={video_id}")
        return video_id

    # ─────────────────────────── check_post_status ────────────────────────

    async def check_post_status(self, post: SocialPost, db: Session) -> Dict[str, Any]:
        """Vérifier le statut réel de la vidéo YouTube via videos.list.

        Statuts YouTube possibles (processingStatus) :
        - processing : YouTube traite encore la vidéo
        - succeeded   : traitement terminé, vidéo disponible
        - failed      : traitement échoué
        - terminated  : traitement interrompu par YouTube

        Pour les vidéos planifiées, on vérifie aussi privacyStatus :
        si publishAt est passé et privacyStatus=public → publication effective.
        """
        # Déjà dans un état terminal côté nous
        if post.status in ("published", "failed"):
            return {"status": post.status, "post_url": post.post_url}

        if not post.post_id or post.post_id.startswith("mock_"):
            # Stub/mock → pas de vérification possible
            return {"status": post.status, "post_url": post.post_url}

        # Récupérer le token d'accès
        connection = db.query(SocialOAuthConnection).filter(
            SocialOAuthConnection.user_id == post.user_id,
            SocialOAuthConnection.provider_name == self.provider_name,
        ).first()

        if not connection:
            return {"status": "failed", "error": "Connexion YouTube non trouvée"}

        try:
            access_token = await self.get_access_token(connection, db)
        except Exception as e:
            return {"status": post.status, "error": f"Token invalide: {e}"}

        # Appel API : videos.list avec parts processing + status
        params = {
            "part": "processingDetails,status,snippet",
            "id": post.post_id,
        }
        headers = {"Authorization": f"Bearer {access_token}"}

        try:
            response = requests.get(
                f"{self.API_URL}/videos",
                params=params,
                headers=headers,
                timeout=15,
            )
            response.raise_for_status()
            data = response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"YouTube check_post_status HTTP error: {e}")
            return {"status": post.status, "error": f"HTTP {e.response.status_code}"}
        except Exception as e:
            logger.error(f"YouTube check_post_status error: {e}")
            return {"status": post.status, "error": str(e)}

        items = data.get("items", [])
        if not items:
            # La vidéo n'existe plus ou n'est pas accessible
            post.status = "failed"
            post.error_message = "Vidéo introuvable sur YouTube (supprimée ou accès refusé)"
            db.commit()
            return {"status": "failed", "error": post.error_message}

        item = items[0]
        processing = item.get("processingDetails", {})
        yt_status = item.get("status", {})
        processing_status = processing.get("processingStatus", "processing")
        privacy_status = yt_status.get("privacyStatus", "private")
        publish_at = yt_status.get("publishAt")

        logger.info(
            f"YouTube video_id={post.post_id}: "
            f"processingStatus={processing_status}, privacyStatus={privacy_status}"
        )

        if processing_status == "succeeded":
            # Traitement terminé — vérifier si planifié ou déjà public
            if post.status == "scheduled" and publish_at:
                # Comparer publishAt avec now
                try:
                    pub_dt = datetime.fromisoformat(
                        publish_at.replace("Z", "+00:00")
                    )
                    if pub_dt <= datetime.now(timezone.utc):
                        post.status = "published"
                        post.published_at = pub_dt
                        logger.info(
                            f"YouTube: vidéo {post.post_id} maintenant publiée "
                            f"(publishAt={publish_at})"
                        )
                    else:
                        logger.info(
                            f"YouTube: vidéo {post.post_id} planifiée pour {publish_at} "
                            f"(traitement OK, publication future)"
                        )
                except Exception:
                    pass
            elif privacy_status in ("public", "unlisted"):
                post.status = "published"
                post.published_at = datetime.now(timezone.utc)
            else:
                # private / traitement terminé → published (la vidéo existe)
                post.status = "published"
                post.published_at = datetime.now(timezone.utc)

        elif processing_status in ("failed", "terminated"):
            processing_failure = processing.get("processingFailureReason", "unknown")
            post.status = "failed"
            post.error_message = (
                f"YouTube: traitement vidéo échoué ({processing_failure})"
            )
            logger.error(
                f"YouTube: traitement {post.post_id} échoué: {processing_failure}"
            )

        else:
            # "processing" ou valeur inconnue → on attend
            post.status = "processing"

        db.commit()

        return {
            "status": post.status,
            "post_url": post.post_url,
            "youtube_processing_status": processing_status,
            "youtube_privacy_status": privacy_status,
            "error": post.error_message,
        }

    # ─────────────────────────── channel_info ─────────────────────────────

    async def get_channel_info(
        self, connection: SocialOAuthConnection, db: Session
    ) -> Dict[str, Any]:
        """Récupérer les infos de la chaîne YouTube connectée.

        Retourne : title, description, thumbnails, statistics, customUrl.
        Utilisé par le frontend avant publication.
        """
        access_token = await self.get_access_token(connection, db)

        headers = {"Authorization": f"Bearer {access_token}"}
        params = {
            "part": "snippet,statistics,contentDetails",
            "mine": "true",
        }

        try:
            response = requests.get(
                f"{self.API_URL}/channels",
                params=params,
                headers=headers,
                timeout=15,
            )
            response.raise_for_status()
            data = response.json()
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 401:
                raise Exception("Token YouTube invalide ou expiré")
            raise Exception(f"YouTube API error: {e.response.status_code}")

        items = data.get("items", [])
        if not items:
            raise Exception(
                "Aucune chaîne YouTube trouvée pour ce compte. "
                "Assurez-vous que le compte a une chaîne YouTube créée."
            )

        channel = items[0]
        snippet = channel.get("snippet", {})
        statistics = channel.get("statistics", {})
        thumbnails = snippet.get("thumbnails", {})
        thumb_url = (
            thumbnails.get("medium", {}).get("url")
            or thumbnails.get("default", {}).get("url")
            or ""
        )

        return {
            "channel_id": channel.get("id", ""),
            "title": snippet.get("title", ""),
            "description": snippet.get("description", ""),
            "custom_url": snippet.get("customUrl", ""),
            "thumbnail_url": thumb_url,
            "subscriber_count": statistics.get("subscriberCount", "0"),
            "video_count": statistics.get("videoCount", "0"),
            "view_count": statistics.get("viewCount", "0"),
            "country": snippet.get("country", ""),
        }


class SocialPublishingManager:
    """Gestionnaire centralisé de publication sociale"""
    
    def __init__(self):
        self.publishers = {
            "tiktok": TikTokPublisher(),
            "youtube": YouTubePublisher(),
            "facebook": FacebookPublisher(),
        }
    
    def get_publisher(self, provider_name: str) -> SocialPublisher:
        """Récupérer un publisher social"""
        if provider_name not in self.publishers:
            raise ValueError(f"Publisher {provider_name} non supporté")
        
        return self.publishers[provider_name]
    
    async def publish_to_platforms(
        self,
        user_id: str,
        video_version_id: str,
        platforms: List[str],
        post_data: Dict[str, Any],
        db: Session
    ) -> List[SocialPost]:
        """Publier une vidéo sur plusieurs plateformes"""
        
        from app.models.video_version import VideoVersion
        from app.models.project import Project
        
        # Récupérer la version vidéo
        # Essayer d'abord par UUID, puis par ID numérique
        video_version = None
        
        # Essayer par UUID d'abord
        try:
            video_version = db.query(VideoVersion).join(Project).filter(
                VideoVersion.uuid == video_version_id,
                Project.user_id == user_id
            ).first()
        except:
            pass
        
        # Si pas trouvé par UUID, essayer par ID numérique
        if not video_version:
            try:
                video_version = db.query(VideoVersion).join(Project).filter(
                    VideoVersion.id == int(video_version_id),
                    Project.user_id == user_id
                ).first()
            except ValueError:
                # Si ce n'est pas un nombre valide
                pass
        
        if not video_version:
            raise ValueError("Version vidéo non trouvée")
        
        posts = []
        errors = []
        
        for platform in platforms:
            # Récupérer la connexion OAuth, quel que soit son statut affiché.
            #
            # Se limiter à « CONNECTED » excluait définitivement toute connexion
            # marquée EXPIRED (simple access token d'une heure arrivé à échéance
            # alors que le refresh token restait valide plusieurs mois) : la
            # publication en mode Excel devenait impossible sans reconnexion
            # manuelle, y compris pour les publications planifiées. Le publisher
            # renouvelle désormais le jeton et ne déclare l'échec que si le
            # refresh token est réellement révoqué.
            connection = db.query(SocialOAuthConnection).filter(
                SocialOAuthConnection.user_id == user_id,
                SocialOAuthConnection.provider_name == platform,
            ).first()

            if not connection:
                logger.warning(f"Pas de connexion {platform} pour l'utilisateur {user_id}")
                errors.append(f"Pas de connexion {platform} active")
                continue

            if (connection.connection_status or "").upper() in ("REVOKED", "FAILED"):
                logger.warning(
                    "Connexion %s révoquée pour l'utilisateur %s — reconnexion requise",
                    platform,
                    user_id,
                )
                errors.append(f"Connexion {platform} révoquée — reconnectez le compte")
                continue
            
            try:
                publisher = self.get_publisher(platform)
                post = await publisher.publish_video(connection, video_version, post_data, db)
                posts.append(post)
                logger.info(f"Publication {platform} initiée avec succès: post_id={post.post_id}")
            except Exception as e:
                logger.error(f"Erreur publication {platform}: {e}")
                errors.append(f"{platform}: {str(e)}")
                
                # Créer un enregistrement d'échec pour le suivi
                failed_post = SocialPost(
                    user_id=user_id,
                    video_version_id=video_version.id,
                    provider_name=platform,
                    status="failed",
                    title=post_data.get("title", ""),
                    error_message=str(e),
                    created_at=datetime.now(timezone.utc)
                )
                db.add(failed_post)
                db.commit()
                db.refresh(failed_post)
                posts.append(failed_post)
        
        if not posts and errors:
            raise ValueError(f"Aucune publication réussie: {'; '.join(errors)}")
        
        return posts


# Instance globale
social_publishing_manager = SocialPublishingManager()
