import os
import requests
import asyncio
from datetime import datetime, timezone
from typing import List, Dict, Any
from sqlalchemy.orm import Session
from app.core.minio_client import minio_client, MINIO_BUCKET
from app.core.config import settings
from app.core.db import get_db
from app.models.video_version import VideoVersion
import logging

logger = logging.getLogger(__name__)

class ExternalServiceMonitor:
    """Service pour monitorer l'état des services externes"""
    
    def __init__(self):
        self.services = {
            "database": self._check_database,
            "minio": self._check_minio,
            "openai": self._check_openai,
            "sora": self._check_sora,
            "did": self._check_did,
            "youtube": self._check_youtube,
            "linkedin": self._check_linkedin,
            "tiktok": self._check_tiktok,
            "json2video": self._check_json2video
        }
    
    async def _check_json2video(self, db: Session) -> Dict[str, Any]:
        """Vérifier la connexion à JSON2Video"""
        try:
            api_key = os.getenv("JSON2VIDEO_API_KEY")
            if not api_key:
                return None
            
            headers = {"x-api-key": api_key}
            # Un appel simple pour vérifier la clé - Pas de paramètre project pour éviter le 400
            response = requests.get("https://api.json2video.com/v2/movies", headers=headers, timeout=10)
            
            # JSON2Video retourne souvent 200 même si le projet n'existe pas, 
            # ce qui nous importe c'est que la clé soit acceptée (pas de 401/403)
            if response.status_code in [200, 404]: 
                return {
                    "id": "json2video",
                    "name": "JSON2Video",
                    "provider": "JSON2Video",
                    "status": "operational",
                    "last_check": datetime.now(timezone.utc).isoformat()
                }
            else:
                return {
                    "id": "json2video",
                    "name": "JSON2Video",
                    "provider": "JSON2Video",
                    "status": "degraded",
                    "last_check": datetime.now(timezone.utc).isoformat(),
                    "error": f"HTTP {response.status_code}"
                }
        except Exception as e:
            return {
                "id": "json2video",
                "name": "JSON2Video",
                "provider": "JSON2Video",
                "status": "down",
                "last_check": datetime.now(timezone.utc).isoformat(),
                "error": str(e)
            }
    
    async def get_all_services_status(self, db: Session) -> List[Dict[str, Any]]:
        """Obtenir le statut de tous les services configurés"""
        status_list = []
        
        for service_name, check_func in self.services.items():
            try:
                status = await check_func(db)
                if status:  # N'inclure que les services configurés
                    status_list.append(status)
            except Exception as e:
                logger.error(f"Erreur lors du check du service {service_name}: {e}")
                # Ajouter un statut d'erreur pour les services configurés mais en erreur
                if self._is_service_configured(service_name):
                    status_list.append({
                        "id": service_name,
                        "name": self._get_service_display_name(service_name),
                        "provider": self._get_service_provider(service_name),
                        "status": "down",
                        "last_check": datetime.now(timezone.utc).isoformat(),
                        "error": str(e)
                    })
        
        return status_list
    
    def _is_service_configured(self, service_name: str) -> bool:
        """Vérifier si un service est configuré"""
        config_checks = {
            "database": True,  # Toujours configuré
            "minio": True,  # Toujours configuré
            "openai": bool(settings.OPENAI_API_KEY),
            "sora": bool(os.getenv("SORA_API_KEY") or settings.OPENAI_API_KEY),
            "did": bool(settings.DID_API_KEY),
            "youtube": bool(settings.YOUTUBE_CLIENT_ID and settings.YOUTUBE_CLIENT_SECRET),
            "linkedin": bool(settings.LINKEDIN_CLIENT_ID and settings.LINKEDIN_CLIENT_SECRET),
            "tiktok": bool(settings.TIKTOK_CLIENT_ID and settings.TIKTOK_CLIENT_SECRET),
            "json2video": bool(os.getenv("JSON2VIDEO_API_KEY"))
        }
        return config_checks.get(service_name, False)
    
    def _get_service_display_name(self, service_name: str) -> str:
        """Obtenir le nom d'affichage du service"""
        display_names = {
            "database": "Base de données MySQL",
            "minio": "Stockage S3/MinIO",
            "openai": "OpenAI (GPT)",
            "sora": "OpenAI Sora",
            "did": "D-ID",
            "youtube": "YouTube",
            "linkedin": "LinkedIn",
            "tiktok": "TikTok",
            "json2video": "JSON2Video"
        }
        return display_names.get(service_name, service_name.title())
    
    def _get_service_provider(self, service_name: str) -> str:
        """Obtenir le fournisseur du service"""
        providers = {
            "database": "MySQL",
            "minio": os.getenv("MINIO_ENDPOINT", "MinIO"),
            "openai": "OpenAI",
            "sora": "OpenAI",
            "did": "D-ID",
            "youtube": "Google",
            "linkedin": "Microsoft",
            "tiktok": "ByteDance",
            "json2video": "JSON2Video"
        }
        return providers.get(service_name, "Unknown")
    
    async def _check_database(self, db: Session) -> Dict[str, Any]:
        """Vérifier la connexion à la base de données"""
        try:
            # Simple requête pour tester la connexion
            from sqlalchemy import text
            db.execute(text('SELECT 1'))
            return {
                "id": "database",
                "name": "Base de données MySQL",
                "provider": "MySQL",
                "status": "operational",
                "last_check": datetime.now(timezone.utc).isoformat()
            }
        except Exception as e:
            return {
                "id": "database",
                "name": "Base de données MySQL",
                "provider": "MySQL",
                "status": "down",
                "last_check": datetime.now(timezone.utc).isoformat(),
                "error": str(e)
            }
    
    async def _check_minio(self, db: Session) -> Dict[str, Any]:
        """Vérifier la connexion à MinIO/S3"""
        try:
            if minio_client.bucket_exists(MINIO_BUCKET):
                # Compter les objets pour donner plus d'infos
                objects = list(minio_client.list_objects(MINIO_BUCKET))
                return {
                    "id": "minio",
                    "name": "Stockage S3/MinIO",
                    "provider": os.getenv("MINIO_ENDPOINT", "MinIO"),
                    "status": "operational",
                    "last_check": datetime.now(timezone.utc).isoformat(),
                    "details": f"{len(objects)} objets dans le bucket"
                }
            else:
                return {
                    "id": "minio",
                    "name": "Stockage S3/MinIO",
                    "provider": os.getenv("MINIO_ENDPOINT", "MinIO"),
                    "status": "degraded",
                    "last_check": datetime.now(timezone.utc).isoformat(),
                    "error": f"Bucket {MINIO_BUCKET} n'existe pas"
                }
        except Exception as e:
            return {
                "id": "minio",
                "name": "Stockage S3/MinIO",
                "provider": os.getenv("MINIO_ENDPOINT", "MinIO"),
                "status": "down",
                "last_check": datetime.now(timezone.utc).isoformat(),
                "error": str(e)
            }
    
    async def _check_openai(self, db: Session) -> Dict[str, Any]:
        """Vérifier la connexion à OpenAI"""
        try:
            if not settings.OPENAI_API_KEY:
                return None
            
            # Test simple avec l'API OpenAI
            headers = {"Authorization": f"Bearer {settings.OPENAI_API_KEY}"}
            response = requests.get("https://api.openai.com/v1/models", headers=headers, timeout=10)
            
            if response.status_code == 200:
                return {
                    "id": "openai",
                    "name": "OpenAI (GPT)",
                    "provider": "OpenAI",
                    "status": "operational",
                    "last_check": datetime.now(timezone.utc).isoformat()
                }
            else:
                return {
                    "id": "openai",
                    "name": "OpenAI (GPT)",
                    "provider": "OpenAI",
                    "status": "degraded",
                    "last_check": datetime.now(timezone.utc).isoformat(),
                    "error": f"HTTP {response.status_code}"
                }
        except Exception as e:
            return {
                "id": "openai",
                "name": "OpenAI (GPT)",
                "provider": "OpenAI",
                "status": "down",
                "last_check": datetime.now(timezone.utc).isoformat(),
                "error": str(e)
            }
    
    async def _check_sora(self, db: Session) -> Dict[str, Any]:
        """Vérifier la connexion à Sora (via OpenAI)"""
        try:
            sora_key = os.getenv("SORA_API_KEY") or settings.OPENAI_API_KEY
            if not sora_key:
                return None
            
            # Sora utilise la même API qu'OpenAI
            headers = {"Authorization": f"Bearer {sora_key}"}
            response = requests.get("https://api.openai.com/v1/models", headers=headers, timeout=10)
            
            if response.status_code == 200:
                return {
                    "id": "sora",
                    "name": "OpenAI Sora",
                    "provider": "OpenAI",
                    "status": "operational",
                    "last_check": datetime.now(timezone.utc).isoformat()
                }
            else:
                return {
                    "id": "sora",
                    "name": "OpenAI Sora",
                    "provider": "OpenAI",
                    "status": "degraded",
                    "last_check": datetime.now(timezone.utc).isoformat(),
                    "error": f"HTTP {response.status_code}"
                }
        except Exception as e:
            return {
                "id": "sora",
                "name": "OpenAI Sora",
                "provider": "OpenAI",
                "status": "down",
                "last_check": datetime.now(timezone.utc).isoformat(),
                "error": str(e)
            }
    
    
    async def _check_did(self, db: Session) -> Dict[str, Any]:
        """Vérifier la connexion à D-ID"""
        try:
            if not settings.DID_API_KEY:
                return None
            
            # Test de l'API D-ID
            headers = {"Authorization": f"Basic {settings.DID_API_KEY}"}
            response = requests.get("https://api.d-id.com/talks/", headers=headers, timeout=10)
            
            if response.status_code in [200, 401]:  # 401 = clé reconnue mais invalide
                status = "operational" if response.status_code == 200 else "degraded"
                return {
                    "id": "did",
                    "name": "D-ID",
                    "provider": "D-ID",
                    "status": status,
                    "last_check": datetime.now(timezone.utc).isoformat()
                }
            else:
                return {
                    "id": "did",
                    "name": "D-ID",
                    "provider": "D-ID",
                    "status": "down",
                    "last_check": datetime.now(timezone.utc).isoformat(),
                    "error": f"HTTP {response.status_code}"
                }
        except Exception as e:
            return {
                "id": "did",
                "name": "D-ID",
                "provider": "D-ID",
                "status": "down",
                "last_check": datetime.now(timezone.utc).isoformat(),
                "error": str(e)
            }
    
    async def _check_youtube(self, db: Session) -> Dict[str, Any]:
        """Vérifier la configuration YouTube"""
        try:
            if not (settings.YOUTUBE_CLIENT_ID and settings.YOUTUBE_CLIENT_SECRET):
                return None
            
            # YouTube nécessite OAuth, on vérifie juste la configuration
            return {
                "id": "youtube",
                "name": "YouTube",
                "provider": "Google",
                "status": "operational",
                "last_check": datetime.now(timezone.utc).isoformat(),
                "details": "Configuré (requiert OAuth pour la publication)"
            }
        except Exception as e:
            return {
                "id": "youtube",
                "name": "YouTube",
                "provider": "Google",
                "status": "down",
                "last_check": datetime.now(timezone.utc).isoformat(),
                "error": str(e)
            }
    
    async def _check_linkedin(self, db: Session) -> Dict[str, Any]:
        """Vérifier la configuration LinkedIn"""
        try:
            if not (settings.LINKEDIN_CLIENT_ID and settings.LINKEDIN_CLIENT_SECRET):
                return None
            
            # LinkedIn nécessite OAuth, on vérifie juste la configuration
            return {
                "id": "linkedin",
                "name": "LinkedIn",
                "provider": "Microsoft",
                "status": "operational",
                "last_check": datetime.now(timezone.utc).isoformat(),
                "details": "Configuré (requiert OAuth pour la publication)"
            }
        except Exception as e:
            return {
                "id": "linkedin",
                "name": "LinkedIn",
                "provider": "Microsoft",
                "status": "down",
                "last_check": datetime.now(timezone.utc).isoformat(),
                "error": str(e)
            }
    
    async def _check_tiktok(self, db: Session) -> Dict[str, Any]:
        """Vérifier la configuration TikTok"""
        try:
            if not (settings.TIKTOK_CLIENT_ID and settings.TIKTOK_CLIENT_SECRET):
                return None
            
            # TikTok nécessite OAuth, on vérifie juste la configuration
            return {
                "id": "tiktok",
                "name": "TikTok",
                "provider": "ByteDance",
                "status": "operational",
                "last_check": datetime.now(timezone.utc).isoformat(),
                "details": "Configuré (requiert OAuth pour la publication)"
            }
        except Exception as e:
            return {
                "id": "tiktok",
                "name": "TikTok",
                "provider": "ByteDance",
                "status": "down",
                "last_check": datetime.now(timezone.utc).isoformat(),
                "error": str(e)
            }

# Instance globale du monitor
monitor = ExternalServiceMonitor()
