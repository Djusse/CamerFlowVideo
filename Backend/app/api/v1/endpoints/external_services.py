from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session
import os
import logging

from app.core.db import get_db
from app.core.config import settings, ENV_FILE_PATH
from app.services.monitor_service import monitor

logger = logging.getLogger(__name__)

router = APIRouter()

# Même fichier que celui utilisé par Pydantic Settings. Cela évite d'écrire
# dans Backend/.env alors que la configuration du projet est à la racine.
_ENV_PATH = ENV_FILE_PATH


def _reload_settings() -> None:
    """Recharge l'instance Pydantic `settings` depuis le .env disque.

    Sans ce rechargement, l'objet `settings` conserve en mémoire les valeurs
    lues au démarrage : apres une configuration via l'interface, la page
    \"Services API\" continuerait d'afficher \"NON CONFIGURE\" alors meme que
    les identifiants ont bien ete ecrits dans le fichier.
    """
    try:
        settings.__init__()  # Relecture du .env par pydantic-settings
    except Exception as exc:  # pragma: no cover - depend de l'environnement
        logger.warning(f"Rechargement des settings impossible : {exc}")

class ServiceConfig(BaseModel):
    """Représentation de l'état de configuration d'un service externe."""
    id: str
    name: str
    provider: str
    configured: bool
    api_key_present: bool
    # Le Client ID n'est pas un secret et peut être réaffiché pour faciliter
    # la modification. Les secrets OAuth ne sont jamais renvoyés au frontend.
    client_id: Optional[str] = None
    client_secret_present: bool = False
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



    # --- Infrastructure de Stockage ---
    minio_endpoint = os.getenv("MINIO_ENDPOINT")
    minio_access_key = os.getenv("MINIO_ACCESS_KEY")
    minio_secret_key = os.getenv("MINIO_SECRET_KEY")
    minio_bucket = os.getenv("MINIO_BUCKET") or os.getenv("MINIO_BUCKET_NAME")
    minio_configured = bool(
        minio_endpoint
        and minio_access_key
        and minio_secret_key
        and minio_bucket
    )
    services.append(ServiceConfig(
        id="minio",
        name="Stockage S3/MinIO",
        provider="Infrastructure Locale/S3",
        configured=minio_configured,
        api_key_present=minio_configured,
        additional_config={
            "endpoint": minio_endpoint,
            "bucket": minio_bucket,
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
        client_id=settings.YOUTUBE_CLIENT_ID,
        client_secret_present=bool(settings.YOUTUBE_CLIENT_SECRET),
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
        client_id=settings.LINKEDIN_CLIENT_ID,
        client_secret_present=bool(settings.LINKEDIN_CLIENT_SECRET),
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
        client_id=settings.TIKTOK_CLIENT_ID,
        client_secret_present=bool(settings.TIKTOK_CLIENT_SECRET),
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
        client_id=settings.FACEBOOK_APP_ID,
        client_secret_present=bool(settings.FACEBOOK_APP_SECRET),
        additional_config={
            "description": "Publication de vidéos sur les Pages Facebook via OAuth.",
            "oauth_required": True
        }
    ))

    # --- Services IA (stack gratuite) ---
    services.append(ServiceConfig(
        id="gemini",
        name="Gemini Flash",
        provider="Google",
        configured=bool(settings.GEMINI_API_KEY),
        api_key_present=bool(settings.GEMINI_API_KEY),
        additional_config={"description": "Provider IA principal (gratuit)."}
    ))

    services.append(ServiceConfig(
        id="groq",
        name="Groq / LLaMA",
        provider="Groq",
        configured=bool(settings.GROQ_API_KEY),
        api_key_present=bool(settings.GROQ_API_KEY),
        additional_config={"description": "Provider IA fallback #1 (gratuit)."}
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

    Important :
    - Les valeurs sont injectées dans `os.environ` pour être actives
      immédiatement dans le process courant.
    - Le fichier .env est mis à jour sur place : toutes les lignes existantes
      (commentaires inclus) sont préservées, seules les variables ciblées sont
      remplacées ou ajoutées.
    - `settings` est rechargé après écriture afin que la page « Services API »
      reflète immédiatement le nouvel état « CONFIGURÉ ».
    """
    service_mappings = {
        "openai_script": {
            "api_key_env": "OPENAI_API_KEY",
            "provider_env": "SCRIPT_PROVIDER"
        },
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
    updated_vars: Dict[str, str] = {}

    def add_value(field_name: str, mapping_key: str) -> None:
        value = getattr(config, field_name, None)
        if mapping_key in mapping and isinstance(value, str) and value.strip():
            updated_vars[mapping[mapping_key]] = value.strip()

    add_value("api_key", "api_key_env")
    add_value("client_id", "client_id_env")
    add_value("client_secret", "client_secret_env")

    if service_id == "openai_script" and config.additional_config:
        if "provider" in config.additional_config:
            provider = config.additional_config["provider"]
            if isinstance(provider, str) and provider.strip():
                updated_vars[mapping["provider_env"]] = provider.strip()

    if not updated_vars:
        raise HTTPException(
            status_code=400,
            detail=(
                "Aucune valeur fournie. Renseignez au moins le Client ID "
                "et le Client Secret."
            ),
        )

    # Application immédiate en mémoire pour le process courant.
    for key, value in updated_vars.items():
        os.environ[key] = value

    # --- Persistance dans le fichier .env (mise à jour sur place) ---
    persistence_success = True
    persistence_error: Optional[str] = None
    try:
        env_file_path = _ENV_PATH
        existing_lines: List[str] = []
        if os.path.exists(env_file_path):
            with open(env_file_path, 'r', encoding='utf-8') as f:
                existing_lines = f.read().splitlines()

        remaining = dict(updated_vars)
        new_lines: List[str] = []
        for raw_line in existing_lines:
            stripped = raw_line.strip()
            if stripped and not stripped.startswith('#') and '=' in stripped:
                key = stripped.split('=', 1)[0].strip()
                if key in remaining:
                    # Remplace la valeur en conservant la position d'origine.
                    new_lines.append(f"{key}={remaining.pop(key)}")
                    continue
            new_lines.append(raw_line)

        # Ajoute les variables encore absentes du fichier.
        for key, value in remaining.items():
            new_lines.append(f"{key}={value}")

        with open(env_file_path, 'w', encoding='utf-8') as f:
            f.write("\n".join(new_lines) + "\n")

        # Recharge les settings pour refléter l'état « CONFIGURÉ » côté UI.
        _reload_settings()
    except Exception as exc:
        persistence_success = False
        persistence_error = str(exc)
        logger.error(f"Échec de persistance .env pour {service_id}: {exc}")

    return {
        "message": f"Service {service_id} mis à jour.",
        "updated_variables": list(updated_vars.keys()),
        "persisted": persistence_success,
        "persistence_error": persistence_error,
        "note": "Les identifiants sont actifs immédiatement."
    }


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
