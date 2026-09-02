from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session
import os

from app.core.db import get_db
from app.core.config import settings
from app.services.monitor_service import monitor

router = APIRouter()

class ServiceConfig(BaseModel):
    """Représentation de l'état de configuration d'un service externe."""
    id: str
    name: str
    provider: str
    configured: bool
    api_key_present: bool
    additional_config: Dict[str, Any] = {}
    status: Optional[str] = None
    last_checked: Optional[str] = None

class ServiceConfigUpdate(BaseModel):
    """Données reçues pour modifier la configuration d'un service tiers."""
    api_key: Optional[str] = None
    client_id: Optional[str] = None
    client_secret: Optional[str] = None
    additional_config: Optional[Dict[str, Any]] = None

@router.get("/services", response_model=List[ServiceConfig])
def get_external_services():
    """
    Répertorie tous les services tiers intégrés à la plateforme.
    """
    services = []

    # --- Services de Génération Textuelle (IA) ---
    services.append(ServiceConfig(
        id="openai_script",
        name="OpenAI (GPT)",
        provider="OpenAI",
        configured=bool(settings.OPENAI_API_KEY),
        api_key_present=bool(settings.OPENAI_API_KEY),
        additional_config={
            "provider": settings.SCRIPT_PROVIDER,
            "description": "Utilisé pour la création de scripts vidéo et de légendes sociales."
        }
    ))

    # --- Services de Rendu Vidéo ---
    services.append(ServiceConfig(
        id="sora",
        name="OpenAI Sora",
        provider="OpenAI",
        configured=bool(os.getenv("SORA_API_KEY") or settings.OPENAI_API_KEY),
        api_key_present=bool(os.getenv("SORA_API_KEY") or settings.OPENAI_API_KEY),
        additional_config={"description": "Génération de vidéos réalistes via l'API Sora."}
    ))

    services.append(ServiceConfig(
        id="json2video",
        name="JSON2Video",
        provider="JSON2Video",
        configured=bool(os.getenv("JSON2VIDEO_API_KEY")),
        api_key_present=bool(os.getenv("JSON2VIDEO_API_KEY")),
        additional_config={"description": "Moteur de rendu basé sur des templates et du JSON."}
    ))

    # --- Infrastructure de Stockage ---
    services.append(ServiceConfig(
        id="minio",
        name="Stockage S3/MinIO",
        provider="Infrastructure Locale/S3",
        configured=True,
        api_key_present=True,
        additional_config={
            "endpoint": os.getenv("MINIO_ENDPOINT"),
            "bucket": os.getenv("MINIO_BUCKET"),
            "description": "Lieu de stockage final des exports vidéos."
        }
    ))

    # --- Plateformes de Destination (Réseaux Sociaux) ---
    services.append(ServiceConfig(
        id="youtube",
        name="YouTube",
        provider="Google",
        configured=bool(settings.YOUTUBE_CLIENT_ID and settings.YOUTUBE_CLIENT_SECRET),
        api_key_present=bool(settings.YOUTUBE_CLIENT_ID and settings.YOUTUBE_CLIENT_SECRET),
        additional_config={
            "description": "Intégration OAuth pour le partage sur YouTube.",
            "oauth_required": True
        }
    ))

    services.append(ServiceConfig(
        id="linkedin",
        name="LinkedIn",
        provider="Microsoft",
        configured=bool(settings.LINKEDIN_CLIENT_ID and settings.LINKEDIN_CLIENT_SECRET),
        api_key_present=bool(settings.LINKEDIN_CLIENT_ID and settings.LINKEDIN_CLIENT_SECRET),
        additional_config={
            "description": "Publication de posts professionnels sur les pages LinkedIn.",
            "oauth_required": True
        }
    ))

    services.append(ServiceConfig(
        id="tiktok",
        name="TikTok",
        provider="ByteDance",
        configured=bool(settings.TIKTOK_CLIENT_ID and settings.TIKTOK_CLIENT_SECRET),
        api_key_present=bool(settings.TIKTOK_CLIENT_ID and settings.TIKTOK_CLIENT_SECRET),
        additional_config={
            "description": "Partage de vidéos courtes sur TikTok.",
            "oauth_required": True
        }
    ))

    services.append(ServiceConfig(
        id="facebook",
        name="Facebook Pages",
        provider="Meta",
        configured=bool(settings.FACEBOOK_APP_ID and settings.FACEBOOK_APP_SECRET),
        api_key_present=bool(settings.FACEBOOK_APP_ID and settings.FACEBOOK_APP_SECRET),
        additional_config={
            "description": "Publication de vidéos sur les Pages Facebook via OAuth.",
            "oauth_required": True
        }
    ))

    # --- Services IA V2 (stack gratuite) ---
    services.append(ServiceConfig(
        id="gemini",
        name="Gemini Flash (Pipeline V2)",
        provider="Google",
        configured=bool(settings.GEMINI_API_KEY),
        api_key_present=bool(settings.GEMINI_API_KEY),
        additional_config={"description": "Provider IA principal du Pipeline V2 (gratuit)."}
    ))

    services.append(ServiceConfig(
        id="groq",
        name="Groq / LLaMA (Pipeline V2)",
        provider="Groq",
        configured=bool(settings.GROQ_API_KEY),
        api_key_present=bool(settings.GROQ_API_KEY),
        additional_config={"description": "Provider IA fallback #1 du Pipeline V2 (gratuit)."}
    ))

    return services


@router.post("/services/{service_id}/configure")
async def configure_service(
    service_id: str,
    config: ServiceConfigUpdate,
    db: Session = Depends(get_db)
):
    """
    Enregistre les nouveaux identifiants pour un service et persiste dans .env.
    """
    try:
        service_mappings = {
            "openai_script": {
                "api_key_env": "OPENAI_API_KEY",
                "provider_env": "SCRIPT_PROVIDER"
            },
            "sora": {"api_key_env": "SORA_API_KEY"},
            "json2video": {"api_key_env": "JSON2VIDEO_API_KEY"},
            "youtube": {
                "client_id_env": "YOUTUBE_CLIENT_ID",
                "client_secret_env": "YOUTUBE_CLIENT_SECRET"
            },
            "linkedin": {
                "client_id_env": "LINKEDIN_CLIENT_ID",
                "client_secret_env": "LINKEDIN_CLIENT_SECRET"
            },
            "tiktok": {
                "client_id_env": "TIKTOK_CLIENT_ID",
                "client_secret_env": "TIKTOK_CLIENT_SECRET"
            },
            "facebook": {
                "client_id_env": "FACEBOOK_APP_ID",
                "client_secret_env": "FACEBOOK_APP_SECRET"
            },
            "gemini": {"api_key_env": "GEMINI_API_KEY"},
            "groq": {"api_key_env": "GROQ_API_KEY"},
        }

        if service_id not in service_mappings:
            raise HTTPException(status_code=404, detail=f"Service {service_id} inconnu.")

        mapping = service_mappings[service_id]
        updated_vars = []

        if config.api_key and "api_key_env" in mapping:
            os.environ[mapping["api_key_env"]] = config.api_key
            updated_vars.append(mapping["api_key_env"])

        if config.client_id and "client_id_env" in mapping:
            os.environ[mapping["client_id_env"]] = config.client_id
            updated_vars.append(mapping["client_id_env"])

        if config.client_secret and "client_secret_env" in mapping:
            os.environ[mapping["client_secret_env"]] = config.client_secret
            updated_vars.append(mapping["client_secret_env"])

        if service_id == "openai_script" and config.additional_config:
            if "provider" in config.additional_config:
                os.environ[mapping["provider_env"]] = config.additional_config["provider"]
                updated_vars.append(mapping["provider_env"])

        try:
            env_file_path = ".env"
            env_vars = {}
            if os.path.exists(env_file_path):
                with open(env_file_path, 'r', encoding='utf-8') as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith('#') and '=' in line:
                            key, value = line.split('=', 1)
                            env_vars[key.strip()] = value.strip()

            for var in updated_vars:
                if var in os.environ:
                    env_vars[var] = os.environ[var]

            with open(env_file_path, 'w', encoding='utf-8') as f:
                for key, value in env_vars.items():
                    f.write(f"{key}={value}\n")

            persistence_success = True
        except Exception:
            persistence_success = False

        return {
            "message": f"Service {service_id} mis à jour.",
            "updated_variables": updated_vars,
            "persisted": persistence_success,
            "note": "Les identifiants sont actifs immédiatement."
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail="Échec de la configuration.")


@router.get("/services/{service_id}/status")
async def get_service_status(service_id: str, db: Session = Depends(get_db)):
    """
    Consulte le moniteur pour l'état de fonctionnement réel d'un service.
    """
    try:
        services_status = await monitor.get_all_services_status(db)
        for service in services_status:
            if service["id"] == service_id:
                return service

        all_services = get_external_services()
        for service in all_services:
            if service.id == service_id:
                return {
                    "id": service.id,
                    "name": service.name,
                    "status": "configured" if service.configured else "not_configured",
                    "configured": service.configured
                }

        raise HTTPException(status_code=404, detail="Service non référencé.")

    except Exception:
        raise HTTPException(status_code=500, detail="Statut indisponible.")


@router.delete("/services/{service_id}/reset")
async def reset_service_configuration(service_id: str):
    """
    Réinitialise les paramètres d'un service pour la session en cours.
    """
    try:
        service_mappings = {
            "openai_script": ["OPENAI_API_KEY", "SCRIPT_PROVIDER"],
            "sora": ["SORA_API_KEY"],
            "json2video": ["JSON2VIDEO_API_KEY"],
            "youtube": ["YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET"],
            "linkedin": ["LINKEDIN_CLIENT_ID", "LINKEDIN_CLIENT_SECRET"],
            "tiktok": ["TIKTOK_CLIENT_ID", "TIKTOK_CLIENT_SECRET"],
            "facebook": ["FACEBOOK_APP_ID", "FACEBOOK_APP_SECRET"],
            "gemini": ["GEMINI_API_KEY"],
            "groq": ["GROQ_API_KEY"],
        }

        if service_id not in service_mappings:
            raise HTTPException(status_code=404, detail="Service non trouvé.")

        removed_vars = []
        for var in service_mappings[service_id]:
            if var in os.environ:
                del os.environ[var]
                removed_vars.append(var)

        return {
            "message": f"Configuration de {service_id} réinitialisée.",
            "removed_variables": removed_vars
        }

    except Exception:
        raise HTTPException(status_code=500, detail="Échec de la réinitialisation.")
