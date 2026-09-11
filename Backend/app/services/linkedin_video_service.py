"""
Service LinkedIn pour l'upload et la publication de vidéos
Implémentation complète de l'API Videos et UGC Posts
"""

import os
import io
import json
import math
import logging
import asyncio
import requests
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.services.oauth_service import oauth_manager
from app.models.social_oauth import SocialOAuthConnection
from app.models.video_version import VideoVersion
from app.core.config import settings

logger = logging.getLogger(__name__)


class LinkedInVideoService:
    """Service complet pour la gestion des vidéos LinkedIn"""
    
    def __init__(self):
        self.base_url = "https://api.linkedin.com/rest"
        self.ugc_url = "https://api.linkedin.com/v2"
        self.api_version = "202502"  # Marketing Version
        
    def get_headers(self, access_token: str) -> Dict[str, str]:
        """Headers standards pour les appels API LinkedIn"""
        return {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "Linkedin-Version": self.api_version,
            "X-Restli-Protocol-Version": "2.0.0"
        }
    
    async def get_person_id(self, access_token: str) -> str:
        """Récupérer l'ID de la personne connectée"""
        url = f"{self.ugc_url}/people/~:(id)"
        headers = self.get_headers(access_token)
        
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        
        data = response.json()
        return data.get("id", "")
    
    async def initialize_video_upload(
        self, 
        access_token: str, 
        video_size: int,
        owner_type: str = "person",
        owner_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Initialiser l'upload vidéo sur LinkedIn
        
        Args:
            access_token: Token d'accès LinkedIn
            video_size: Taille du fichier en octets
            owner_type: "person" ou "organization"
            owner_id: ID du propriétaire (optionnel, auto-détecté si non fourni)
            
        Returns:
            Dict avec video_urn et instructions d'upload
        """
        if not owner_id:
            owner_id = await self.get_person_id(access_token)
            owner_type = "person"
        
        owner_urn = f"urn:li:{owner_type}:{owner_id}"
        
        url = f"{self.base_url}/videos"
        headers = self.get_headers(access_token)
        
        payload = {
            "initializeUploadRequest": {
                "owner": owner_urn,
                "fileSizeBytes": video_size,
                "uploadCaptions": False,
                "uploadThumbnail": False
            }
        }
        
        logger.info(f"LinkedIn: Initialisation upload vidéo - Taille: {video_size} bytes, Owner: {owner_urn}")
        
        response = requests.post(url, headers=headers, json=payload)
        response.raise_for_status()
        
        data = response.json()
        video_info = data.get("value", {})
        
        logger.info(f"LinkedIn: Upload initialisé - Video URN: {video_info.get('video')}")
        
        return {
            "video_urn": video_info.get("video"),
            "upload_instructions": video_info.get("uploadInstructions", []),
            "upload_urls_expire_at": video_info.get("uploadUrlsExpireAt"),
            "upload_token": video_info.get("uploadToken")
        }
    
    def split_video_into_chunks(self, video_data: bytes, chunk_size: int = 4194303) -> List[bytes]:
        """
        Diviser une vidéo en chunks pour l'upload LinkedIn
        
        Args:
            video_data: Données binaires de la vidéo
            chunk_size: Taille des chunks (4MB par défaut LinkedIn)
            
        Returns:
            Liste des chunks
        """
        chunks = []
        for i in range(0, len(video_data), chunk_size):
            chunk = video_data[i:i + chunk_size]
            chunks.append(chunk)
        
        logger.info(f"LinkedIn: Vidéo divisée en {len(chunks)} chunks")
        return chunks
    
    async def upload_video_chunk(
        self, 
        upload_url: str, 
        chunk_data: bytes, 
        chunk_index: int,
        first_byte: int,
        last_byte: int
    ) -> bool:
        """
        Uploader un chunk vidéo
        
        Args:
            upload_url: URL d'upload pour ce chunk
            chunk_data: Données du chunk
            chunk_index: Index du chunk
            first_byte: Premier octet
            last_byte: Dernier octet
            
        Returns:
            True si succès
        """
        headers = {
            "Content-Type": "application/octet-stream",
            "Content-Range": f"bytes {first_byte}-{last_byte}"
        }
        
        try:
            response = requests.put(upload_url, headers=headers, data=chunk_data)
            response.raise_for_status()
            
            logger.debug(f"LinkedIn: Chunk {chunk_index} uploadé avec succès")
            return True
            
        except requests.RequestException as e:
            logger.error(f"LinkedIn: Erreur upload chunk {chunk_index}: {e}")
            raise
    
    async def upload_video_complete(
        self, 
        access_token: str, 
        video_urn: str, 
        video_data: bytes
    ) -> bool:
        """
        Upload complet d'une vidéo (tous les chunks)
        
        Args:
            access_token: Token d'accès LinkedIn
            video_urn: URN de la vidéo
            video_data: Données binaires complètes
            
        Returns:
            True si succès
        """
        # Diviser en chunks
        chunks = self.split_video_into_chunks(video_data)
        
        # Récupérer les instructions d'upload
        upload_info = await self.initialize_video_upload(access_token, len(video_data))
        upload_instructions = upload_info.get("upload_instructions", [])
        
        # Uploader chaque chunk
        for i, chunk in enumerate(chunks):
            if i < len(upload_instructions):
                instruction = upload_instructions[i]
                await self.upload_video_chunk(
                    upload_url=instruction.get("uploadUrl"),
                    chunk_data=chunk,
                    chunk_index=i,
                    first_byte=instruction.get("firstByte", 0),
                    last_byte=instruction.get("lastByte", len(chunk) - 1)
                )
            else:
                logger.error(f"LinkedIn: Plus d'instructions d'upload pour le chunk {i}")
                raise Exception("Instructions d'upload insuffisantes")
        
        # Finaliser l'upload
        return await self.finalize_video_upload(access_token, video_urn)
    
    async def finalize_video_upload(self, access_token: str, video_urn: str) -> bool:
        """
        Finaliser l'upload vidéo
        
        Args:
            access_token: Token d'accès LinkedIn
            video_urn: URN de la vidéo
            
        Returns:
            True si succès
        """
        url = f"{self.base_url}/videos"
        headers = self.get_headers(access_token)
        
        payload = {
            "finalizeUploadRequest": {
                "video": video_urn,
                "uploadToken": ""  # Token vide pour finalisation
            }
        }
        
        try:
            response = requests.post(url, headers=headers, json=payload)
            response.raise_for_status()
            
            logger.info(f"LinkedIn: Upload vidéo finalisé - {video_urn}")
            return True
            
        except requests.RequestException as e:
            logger.error(f"LinkedIn: Erreur finalisation upload: {e}")
            raise
    
    async def create_video_post(
        self,
        access_token: str,
        video_urn: str,
        text: str,
        owner_type: str = "person",
        owner_id: Optional[str] = None,
        visibility: str = "PUBLIC"
    ) -> Dict[str, Any]:
        """
        Créer un post vidéo sur LinkedIn
        
        Args:
            access_token: Token d'accès LinkedIn
            video_urn: URN de la vidéo uploadée
            text: Texte du post (max 3000 caractères)
            owner_type: "person" ou "organization"
            owner_id: ID du propriétaire
            visibility: "PUBLIC" ou "CONNECTIONS"
            
        Returns:
            Dict avec post_id et permalink
        """
        if not owner_id:
            owner_id = await self.get_person_id(access_token)
            owner_type = "person"
        
        owner_urn = f"urn:li:{owner_type}:{owner_id}"
        
        # Limiter le texte à 3000 caractères
        if len(text) > 3000:
            text = text[:2997] + "..."
            logger.warning("LinkedIn: Texte tronqué à 3000 caractères")
        
        url = f"{self.ugc_url}/ugcPosts"
        headers = self.get_headers(access_token)
        
        payload = {
            "author": owner_urn,
            "lifecycleState": "PUBLISHED",
            "specificContent": {
                "com.linkedin.ugc.ShareContent": {
                    "media": [
                        {
                            "media": video_urn,
                            "status": "READY",
                            "title": {
                                "attributes": [],
                                "text": "Video Post"
                            }
                        }
                    ],
                    "shareCommentary": {
                        "attributes": [],
                        "text": text
                    },
                    "shareMediaCategory": "VIDEO"
                }
            },
            "visibility": {
                "com.linkedin.ugc.MemberNetworkVisibility": visibility
            }
        }
        
        logger.info(f"LinkedIn: Création post vidéo - Owner: {owner_urn}")
        
        response = requests.post(url, headers=headers, json=payload)
        response.raise_for_status()
        
        post_id = response.headers.get("x-restli-id")
        logger.info(f"LinkedIn: Post créé - ID: {post_id}")
        
        return {
            "post_id": post_id,
            "status": "PUBLISHED",
            "author": owner_urn,
            "created_at": datetime.now(timezone.utc).isoformat()
        }
    
    async def get_post_permalink(self, access_token: str, post_id: str) -> str:
        """
        Récupérer le permalink d'un post
        
        Args:
            access_token: Token d'accès LinkedIn
            post_id: ID du post
            
        Returns:
            URL du post
        """
        url = f"{self.ugc_url}/ugcPosts/{post_id}"
        headers = self.get_headers(access_token)
        
        try:
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            
            data = response.json()
            # Le permalink est généralement dans les données du post
            return data.get("permalink", f"https://www.linkedin.com/feed/update/urn:li:activity:{post_id}")
            
        except requests.RequestException as e:
            logger.error(f"LinkedIn: Erreur récupération permalink: {e}")
            return f"https://www.linkedin.com/feed/update/urn:li:activity:{post_id}"
    
    async def complete_video_publish_workflow(
        self,
        connection: SocialOAuthConnection,
        video_version: VideoVersion,
        title: str,
        description: str,
        db: Session
    ) -> Dict[str, Any]:
        """
        Workflow complet de publication vidéo
        
        Args:
            connection: Connexion OAuth LinkedIn
            video_version: Version vidéo à publier
            title: Titre de la vidéo
            description: Description du post
            db: Session base de données
            
        Returns:
            Dict avec résultats de la publication
        """
        try:
            # 1. Récupérer le token d'accès
            access_token = await oauth_manager.get_valid_token("linkedin", connection.user_id, db)
            
            # 2. Récupérer les données vidéo
            video_data = await self._get_video_data(video_version)
            
            # 3. Upload complet de la vidéo
            upload_info = await self.initialize_video_upload(access_token, len(video_data))
            video_urn = upload_info["video_urn"]
            
            await self.upload_video_complete(access_token, video_urn, video_data)
            
            # 4. Créer le post
            post_text = f"{title}\n\n{description}"
            post_result = await self.create_video_post(access_token, video_urn, post_text)
            
            # 5. Récupérer le permalink
            permalink = await self.get_post_permalink(access_token, post_result["post_id"])
            
            return {
                "success": True,
                "post_id": post_result["post_id"],
                "video_urn": video_urn,
                "permalink": permalink,
                "published_at": post_result["created_at"]
            }
            
        except Exception as e:
            logger.error(f"LinkedIn: Erreur workflow publication: {e}")
            return {
                "success": False,
                "error": str(e),
                "published_at": None
            }
    
    async def _get_video_data(self, video_version: VideoVersion) -> bytes:
        """Récupérer les octets réels de la vidéo à publier."""
        if video_version.data:
            return bytes(video_version.data)

        if not video_version.video_url:
            raise ValueError("Données vidéo indisponibles pour LinkedIn")

        def download() -> bytes:
            response = requests.get(
                video_version.video_url,
                timeout=120,
                headers={"Accept": "video/*,application/octet-stream"},
            )
            response.raise_for_status()
            content = response.content
            if not content:
                raise ValueError("La source vidéo LinkedIn est vide")
            return content

        return await asyncio.to_thread(download)


# Instance globale du service
linkedin_video_service = LinkedInVideoService()
