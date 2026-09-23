"""
Endpoints API pour OAuth et publication sociale
"""

from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from typing import Dict, Any, List, Optional, Literal
from pydantic import BaseModel, Field

from app.core.db import get_db
from app.api.deps import get_current_active_user
from app.models.user import User
from app.models.social_oauth import SocialOAuthConnection, SocialPost
from app.models.zernio import ZernioLinkedInConnection, ZernioTikTokConnection
from app.models.video_version import VideoVersion
from app.models.project import Project
from app.models.pipeline import PipelineRow, PipelineStatus
from app.models.enums import WorkflowStatus
from app.models.video_settings import VideoSettings
from app.services.oauth_service import oauth_manager
from app.services.pipeline_publication_service import pipeline_publication_service
from app.services.social_publishing import social_publishing_manager
from app.services.social_simulation import social_simulation_service
from app.services.zernio_client import (
    ZernioAPIError,
    ZernioConfigurationError,
    zernio_client,
)
from app.services.ai_service import ai_service
from app.core.config import settings
from datetime import datetime, timezone

router = APIRouter()

# Log pour vérifier que le module se charge
import logging
logger = logging.getLogger(__name__)
logger.info("Module social.py chargé avec succès")


# Pydantic Models
class OAuthInitResponse(BaseModel):
    auth_url: str
    state: str
    provider: str
    code_verifier: str  # Nécessaire pour compléter le flow PKCE lors du callback


class OAuthCallbackRequest(BaseModel):
    provider: str
    code: str
    state: str
    code_verifier: str


class SocialConnection(BaseModel):
    id: str
    provider: str
    provider_account_id: str
    connection_status: str
    created_at: str
    updated_at: str


class PublishVideoRequest(BaseModel):
    video_version_id: str
    platforms: List[str]
    title: str
    # La simulation est le mode par défaut et ne contacte aucune API externe.
    publication_mode: Literal["SIMULATION", "REAL"] = "SIMULATION"
    # Une publication réelle exige une confirmation explicite du client.
    real_publication_confirmed: bool = False
    description: Optional[str] = ""
    privacy_level: Optional[str] = "PUBLIC_TO_EVERYONE"
    scheduled_at: Optional[datetime] = None
    # Mode de planification explicite (NOW = immédiat, LATER = programmé).
    # Champ optionnel : il ne modifie pas le comportement historique.
    schedule_mode: Optional[str] = None
    # TikTok-specific fields
    is_aigc: Optional[bool] = True  # Marquer comme contenu IA (défaut: True pour CamerFlowVideo)
    source_mode: Optional[str] = "PULL_FROM_URL"  # PULL_FROM_URL ou FILE_UPLOAD
    video_cover_timestamp_ms: Optional[int] = 1000  # Frame de la miniature en ms


class PublishVideoResponse(BaseModel):
    success: bool
    publication_mode: Literal["SIMULATION", "REAL"]
    posts: List[Dict[str, Any]]
    message: str


class PostStatusResponse(BaseModel):
    post_id: str
    provider_post_id: Optional[str] = None
    platform: str
    status: str
    post_url: Optional[str] = None
    error: Optional[str] = None
    published_at: Optional[datetime] = None
    tiktok_status: Optional[str] = None          # Statut brut TikTok (PROCESSING_UPLOAD, etc.)
    youtube_processing_status: Optional[str] = None  # Statut traitement YouTube (succeeded, processing...)
    youtube_privacy_status: Optional[str] = None     # Visibilité réelle YouTube (public, private, unlisted)


class GenerateCaptionRequest(BaseModel):
    video_version_id: str
    # Plateforme visée : permet d'adapter le ton et la longueur de la légende.
    platform: Optional[str] = "tiktok"
    # Hashtags déjà validés par l'utilisateur : ils sont conservés tels quels
    # afin que la génération IA ne détruise jamais un travail existant.
    hashtags: Optional[str] = ""


class GenerateCaptionResponse(BaseModel):
    caption: str
    hashtags: Optional[str] = ""
    success: bool


class PublicationDraftResponse(BaseModel):
    """Brouillon de publication pré-rempli pour la page Publication."""
    project_id: str
    project_name: str
    publication_type: str
    platform: Optional[str] = None
    caption: str = ""
    hashtags: str = ""
    title: str = ""
    video_version_id: Optional[str] = None
    video_url: Optional[str] = None
    message: Optional[str] = None
    limits: Dict[str, Any] = {}
    last_posts: List[Dict[str, Any]] = []


class ZernioTikTokConnectRequest(BaseModel):
    """Identifiants confirmés après la connexion TikTok dans Zernio."""

    profile_id: str = Field(min_length=1, max_length=255)
    account_id: Optional[str] = Field(default=None, max_length=255)
    tiktok_handle: Optional[str] = Field(default=None, max_length=255)
    display_name: Optional[str] = Field(default=None, max_length=255)
    scopes: List[str] = Field(default_factory=list)


class ZernioTikTokDryRunRequest(BaseModel):
    """Données minimales du test de publication TikTok Zernio."""

    video_version_id: str
    title: Optional[str] = None
    caption: str = ""
    is_aigc: Optional[bool] = True


class ZernioLinkedInConnectRequest(BaseModel):
    """Page entreprise LinkedIn confirmée dans le workspace Zernio."""

    profile_id: str = Field(min_length=1, max_length=255)
    account_id: str = Field(min_length=1, max_length=255)
    organization_urn: str = Field(
        pattern=r"^urn:li:organization:\d+$",
        max_length=255,
    )
    organization_name: Optional[str] = Field(default=None, max_length=255)
    display_name: Optional[str] = Field(default=None, max_length=255)
    scopes: List[str] = Field(default_factory=list)


class ZernioLinkedInDryRunRequest(BaseModel):
    content: str = ""
    video_version_id: Optional[str] = None


@router.get("/zernio/status")
async def get_zernio_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Retourne l'état de configuration sans jamais exposer la clé API."""
    connection = (
        db.query(ZernioTikTokConnection)
        .filter(
            ZernioTikTokConnection.user_id == current_user.id,
            ZernioTikTokConnection.connection_status == "CONNECTED",
        )
        .order_by(ZernioTikTokConnection.updated_at.desc())
        .first()
    )
    return {
        "configured": zernio_client.is_configured,
        "connection": _serialize_zernio_connection(connection),
        "steps": {
            "backend_configured": zernio_client.is_configured,
            "tiktok_connected": bool(connection),
            "account_resolved": bool(connection and connection.account_id),
            "creator_info_synced": bool(connection and connection.creator_info),
            "public_tiktok_allowed": _public_tiktok_allowed(connection),
        },
    }


@router.get("/zernio/tiktok/connect")
async def get_zernio_tiktok_connect_url(
    profile_id: Optional[str] = Query(None, max_length=255),
    current_user: User = Depends(get_current_active_user),
):
    """Fournit l'URL officielle Zernio pour l'étape de connexion TikTok."""
    if not profile_id or not profile_id.strip():
        raise HTTPException(
            status_code=422,
            detail="Le profile_id Zernio est obligatoire pour connecter TikTok.",
        )

    try:
        auth_url = await zernio_client.get_tiktok_connect_url(
            profile_id=profile_id,
            redirect_uri=settings.OAUTH_REDIRECT_URI,
        )
        return {
            "success": True,
            "provider": "zernio_tiktok",
            "auth_url": auth_url,
        }
    except ZernioAPIError as exc:
        detail = str(exc)
        status_code = exc.status_code or 502
        if isinstance(exc.payload, dict):
            code = exc.payload.get("code")
            if code == "profile_not_found":
                detail = (
                    "Zernio ne trouve pas ce profile_id dans le workspace associé à "
                    "la clé API du backend. Vérifiez que le profile_id et la clé "
                    "ZERNIO_API_KEY appartiennent au même workspace, puis redémarrez "
                    "le backend après toute modification du .env. (code=profile_not_found)"
                )
                status_code = 404
            elif code:
                detail = f"{detail} (code={code})"
        raise HTTPException(
            status_code=status_code,
            detail=detail,
        ) from exc
    except (ZernioConfigurationError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.put("/zernio/tiktok/connection")
async def save_zernio_tiktok_connection(
    request: ZernioTikTokConnectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Enregistre le profil et le compte TikTok confirmés dans Zernio.

    Zernio ne documentant pas dans la page TikTok fournie un callback CamerFlow
    complet, cette route est le point de rattachement explicite après l'étape
    de connexion hébergée par Zernio.
    """
    connection = (
        db.query(ZernioTikTokConnection)
        .filter(
            ZernioTikTokConnection.user_id == current_user.id,
            ZernioTikTokConnection.profile_id == request.profile_id,
        )
        .first()
    )
    if connection is None:
        connection = ZernioTikTokConnection(
            user_id=str(current_user.id),
            profile_id=request.profile_id,
        )
        db.add(connection)

    connection.account_id = request.account_id
    connection.tiktok_handle = request.tiktok_handle
    connection.display_name = request.display_name
    connection.scopes = request.scopes
    connection.connection_status = "CONNECTED"
    connection.last_error = None
    db.commit()
    db.refresh(connection)
    return {"success": True, "connection": _serialize_zernio_connection(connection)}


@router.get("/zernio/tiktok/connection")
async def get_zernio_tiktok_connection(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    connection = (
        db.query(ZernioTikTokConnection)
        .filter(
            ZernioTikTokConnection.user_id == current_user.id,
            ZernioTikTokConnection.connection_status == "CONNECTED",
        )
        .order_by(ZernioTikTokConnection.updated_at.desc())
        .first()
    )
    if connection is None:
        raise HTTPException(status_code=404, detail="Aucune connexion TikTok Zernio active")
    return {"success": True, "connection": _serialize_zernio_connection(connection)}


@router.post("/zernio/tiktok/creator-info")
async def sync_zernio_tiktok_creator_info(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Étape 5 : synchronise les capacités TikTok et évalue le mode public."""
    connection = _get_zernio_connection(db, str(current_user.id))
    if not connection.account_id:
        raise HTTPException(
            status_code=409,
            detail="Le account_id TikTok Zernio doit être renseigné avant creator-info",
        )
    try:
        creator_info = await zernio_client.get_tiktok_creator_info(
            account_id=connection.account_id,
        )
        connection.creator_info = creator_info
        connection.creator_info_synced_at = datetime.utcnow()
        connection.last_error = None
        db.commit()
        db.refresh(connection)
        public_allowed, public_error = _public_tiktok_check(creator_info)
        return {
            "success": True,
            "public_allowed": public_allowed,
            "public_error": public_error,
            "creator_info": creator_info,
            "connection": _serialize_zernio_connection(connection),
        }
    except (ZernioAPIError, ZernioConfigurationError) as exc:
        connection.last_error = str(exc)
        db.commit()
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/zernio/tiktok/dry-run")
async def dry_run_zernio_tiktok(
    request: ZernioTikTokDryRunRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Étape 8 : vérifie un envoi sans publier sur TikTok."""
    connection = _get_zernio_connection(db, str(current_user.id))
    if not connection.account_id:
        raise HTTPException(status_code=409, detail="Compte TikTok Zernio non résolu")
    video_version = _get_user_video_version(db, str(current_user.id), request.video_version_id)
    if not video_version or not video_version.video_url:
        raise HTTPException(status_code=404, detail="Vidéo générée introuvable")
    if not video_version.video_url.lower().startswith("https://"):
        raise HTTPException(status_code=422, detail="La vidéo doit être accessible par une URL HTTPS")

    try:
        creator_info = await zernio_client.get_tiktok_creator_info(
            account_id=connection.account_id,
        )
        zernio_client.validate_public_tiktok_capabilities(creator_info)
        result = await zernio_client.dry_run_post(
            account_id=connection.account_id,
            video_url=video_version.video_url,
            caption=request.caption,
            title=request.title,
            is_aigc=request.is_aigc,
        )
        return {"success": True, "dry_run": result}
    except (ZernioAPIError, ZernioConfigurationError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/zernio/linkedin/status")
async def get_zernio_linkedin_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    connection = _get_zernio_linkedin_connection(
        db, str(current_user.id), required=False
    )
    return {
        "configured": zernio_client.is_configured,
        "connection": _serialize_zernio_linkedin_connection(connection),
        "steps": {
            "backend_configured": zernio_client.is_configured,
            "linkedin_connected": bool(connection),
            "account_resolved": bool(connection and connection.account_id),
            "organization_selected": bool(connection and connection.organization_urn),
            "account_health_synced": bool(
                connection and connection.account_health_synced_at
            ),
            "publish_ready": _linkedin_zernio_ready(connection),
        },
    }


def _zernio_connect_error_detail(exc: ZernioAPIError) -> str:
    """Traduit le refus de quota Zernio en consigne actionnable.

    Zernio renvoie ``402 {"error": "free_tier_exceeded"}`` dès que le workspace
    atteint la limite de comptes du forfait gratuit. Ce refus porte uniquement
    sur l'ouverture d'une *nouvelle* connexion : un compte déjà rattaché reste
    exploitable via ``/zernio/linkedin/accounts``.
    """
    raw = str(exc)
    quota_refused = exc.status_code == 402 or "free_tier_exceeded" in raw.lower()
    if not quota_refused:
        return raw
    return (
        "Quota Zernio atteint (2 comptes sur le forfait gratuit). "
        "Votre compte LinkedIn est déjà connecté : utilisez "
        "« Compte déjà connecté »."
    )


@router.get("/zernio/linkedin/connect")
async def get_zernio_linkedin_connect_url(
    profile_id: str = Query(..., min_length=1, max_length=255),
    current_user: User = Depends(get_current_active_user),
):
    try:
        auth_url = await zernio_client.get_linkedin_connect_url(
            profile_id=profile_id,
            redirect_uri=settings.OAUTH_REDIRECT_URI,
        )
        return {
            "success": True,
            "provider": "zernio_linkedin",
            "auth_url": auth_url,
        }
    except ZernioAPIError as exc:
        raise HTTPException(
            status_code=exc.status_code or 502,
            detail=_zernio_connect_error_detail(exc),
        ) from exc
    except (ZernioConfigurationError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/zernio/linkedin/accounts")
async def list_zernio_linkedin_accounts(
    profile_id: Optional[str] = Query(None, max_length=255),
    current_user: User = Depends(get_current_active_user),
):
    try:
        accounts = await zernio_client.list_linkedin_accounts(profile_id=profile_id)
        return {"success": True, "accounts": accounts}
    except (ZernioAPIError, ZernioConfigurationError, ValueError) as exc:
        status_code = exc.status_code if isinstance(exc, ZernioAPIError) else 400
        raise HTTPException(status_code=status_code or 502, detail=str(exc)) from exc


@router.get("/zernio/linkedin/organizations")
async def list_zernio_linkedin_organizations(
    account_id: str = Query(..., min_length=1, max_length=255),
    current_user: User = Depends(get_current_active_user),
):
    try:
        organizations = await zernio_client.get_linkedin_organizations(
            account_id=account_id
        )
        return {"success": True, "organizations": organizations}
    except (ZernioAPIError, ZernioConfigurationError, ValueError) as exc:
        status_code = exc.status_code if isinstance(exc, ZernioAPIError) else 400
        raise HTTPException(status_code=status_code or 502, detail=str(exc)) from exc


@router.put("/zernio/linkedin/connection")
async def save_zernio_linkedin_connection(
    request: ZernioLinkedInConnectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    connection = (
        db.query(ZernioLinkedInConnection)
        .filter(
            ZernioLinkedInConnection.user_id == str(current_user.id),
            ZernioLinkedInConnection.organization_urn == request.organization_urn,
        )
        .first()
    )
    if connection is None:
        connection = ZernioLinkedInConnection(
            user_id=str(current_user.id),
            organization_urn=request.organization_urn,
        )
        db.add(connection)
    connection.profile_id = request.profile_id.strip()
    connection.account_id = request.account_id.strip()
    connection.organization_name = request.organization_name
    connection.display_name = request.display_name
    connection.scopes = request.scopes
    connection.connection_status = "CONNECTED"
    connection.last_error = None
    db.commit()
    db.refresh(connection)
    return {
        "success": True,
        "connection": _serialize_zernio_linkedin_connection(connection),
    }


@router.post("/zernio/linkedin/account-health")
async def sync_zernio_linkedin_account_health(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    connection = _get_zernio_linkedin_connection(db, str(current_user.id))
    try:
        health = await zernio_client.get_account_health(
            account_id=connection.account_id
        )
        connection.account_health = health
        connection.account_health_synced_at = datetime.utcnow()
        connection.last_error = None
        db.commit()
        db.refresh(connection)
        return {
            "success": True,
            "publish_ready": _linkedin_zernio_ready(connection),
            "account_health": health,
            "connection": _serialize_zernio_linkedin_connection(connection),
        }
    except (ZernioAPIError, ZernioConfigurationError, ValueError) as exc:
        connection.last_error = str(exc)
        db.commit()
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/zernio/linkedin/dry-run")
async def dry_run_zernio_linkedin(
    request: ZernioLinkedInDryRunRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    connection = _get_zernio_linkedin_connection(db, str(current_user.id))
    video_url = None
    if request.video_version_id:
        video_version = _get_user_video_version(
            db, str(current_user.id), request.video_version_id
        )
        if not video_version or not video_version.video_url:
            raise HTTPException(status_code=404, detail="Vidéo générée introuvable")
        video_url = video_version.video_url
    if not request.content.strip() and not video_url:
        raise HTTPException(
            status_code=422, detail="Le dry-run exige un message ou une vidéo"
        )
    try:
        result = await zernio_client.dry_run_linkedin_post(
            account_id=connection.account_id,
            organization_urn=connection.organization_urn,
            content=request.content,
            video_url=video_url,
        )
        return {"success": True, "dry_run": result}
    except (ZernioAPIError, ZernioConfigurationError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/zernio/linkedin/connection")
async def disconnect_zernio_linkedin(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    connection = _get_zernio_linkedin_connection(db, str(current_user.id))
    connection.connection_status = "DISCONNECTED"
    db.commit()
    return {"success": True}


def _get_zernio_connection(db: Session, user_id: str) -> ZernioTikTokConnection:
    connection = (
        db.query(ZernioTikTokConnection)
        .filter(
            ZernioTikTokConnection.user_id == user_id,
            ZernioTikTokConnection.connection_status == "CONNECTED",
        )
        .order_by(ZernioTikTokConnection.updated_at.desc())
        .first()
    )
    if connection is None:
        raise HTTPException(status_code=404, detail="Aucune connexion TikTok Zernio active")
    return connection


def _get_zernio_linkedin_connection(
    db: Session,
    user_id: str,
    *,
    required: bool = True,
) -> Optional[ZernioLinkedInConnection]:
    connection = (
        db.query(ZernioLinkedInConnection)
        .filter(
            ZernioLinkedInConnection.user_id == user_id,
            ZernioLinkedInConnection.connection_status == "CONNECTED",
        )
        .order_by(ZernioLinkedInConnection.updated_at.desc())
        .first()
    )
    if required and connection is None:
        raise HTTPException(
            status_code=404,
            detail="Aucune page LinkedIn entreprise Zernio active",
        )
    return connection


def _linkedin_zernio_ready(
    connection: Optional[ZernioLinkedInConnection],
) -> bool:
    if not connection:
        return False
    health = connection.account_health
    can_post = None
    if isinstance(health, dict):
        can_post = health.get("canPost", health.get("can_post"))
    # L'endpoint health n'est pas requis par tous les comptes Zernio. Une page
    # sélectionnée reste prête tant que health ne la déclare pas explicitement
    # incapable de publier.
    return bool(
        connection.account_id
        and connection.organization_urn
        and can_post is not False
    )


def _serialize_zernio_linkedin_connection(
    connection: Optional[ZernioLinkedInConnection],
) -> Optional[Dict[str, Any]]:
    if connection is None:
        return None
    return {
        "id": str(connection.id),
        "profile_id": connection.profile_id,
        "account_id": connection.account_id,
        "organization_urn": connection.organization_urn,
        "organization_name": connection.organization_name,
        "display_name": connection.display_name,
        "scopes": connection.scopes or [],
        "connection_status": connection.connection_status,
        "account_health": connection.account_health,
        "account_health_synced_at": (
            connection.account_health_synced_at.isoformat()
            if connection.account_health_synced_at
            else None
        ),
        "last_error": connection.last_error,
    }


def _get_user_video_version(db: Session, user_id: str, video_version_id: str) -> Optional[VideoVersion]:
    video_version = (
        db.query(VideoVersion)
        .join(Project)
        .filter(VideoVersion.uuid == video_version_id, Project.user_id == user_id)
        .first()
    )
    if video_version is None:
        try:
            video_version = (
                db.query(VideoVersion)
                .join(Project)
                .filter(VideoVersion.id == int(video_version_id), Project.user_id == user_id)
                .first()
            )
        except ValueError:
            return None
    return video_version


def _public_tiktok_check(creator_info: Dict[str, Any]) -> tuple[bool, Optional[str]]:
    try:
        zernio_client.validate_public_tiktok_capabilities(creator_info)
        return True, None
    except ZernioAPIError as exc:
        return False, str(exc)


def _public_tiktok_allowed(connection: Optional[ZernioTikTokConnection]) -> bool:
    if not connection or not isinstance(connection.creator_info, dict):
        return False
    allowed, _ = _public_tiktok_check(connection.creator_info)
    return allowed


async def _refresh_zernio_post_status(post: SocialPost, db: Session) -> None:
    """Actualise un post TikTok ou LinkedIn Zernio."""
    provider = post.provider_name.strip().lower()
    platform_by_provider = {
        "tiktok_zernio": "tiktok",
        "linkedin_zernio": "linkedin",
    }
    platform = platform_by_provider.get(provider)
    if not platform or not post.post_id:
        return
    if post.status not in {"processing", "pending"}:
        return

    try:
        result = await zernio_client.get_post_status(
            post_id=post.post_id,
            platform=platform,
        )
    except (ZernioAPIError, ZernioConfigurationError) as exc:
        logger.warning("Suivi Zernio indisponible pour %s : %s", post.id, exc)
        return

    normalized_status = (result.status or "processing").lower()
    if normalized_status in {"published", "completed", "success"}:
        local_status = "published"
    elif normalized_status in {"failed", "error", "cancelled", "canceled"}:
        local_status = "failed"
    else:
        local_status = "processing"

    post.status = local_status
    if result.post_id:
        post.post_id = result.post_id
    if result.post_url:
        post.post_url = result.post_url

    if local_status == "published":
        if result.published_at:
            try:
                post.published_at = datetime.fromisoformat(
                    result.published_at.replace("Z", "+00:00")
                )
            except ValueError:
                logger.warning(
                    "Date publishedAt Zernio invalide pour %s : %s",
                    post.id,
                    result.published_at,
                )
        if post.published_at is None:
            post.published_at = datetime.now(timezone.utc)
        post.error_message = None
    elif local_status == "failed":
        post.error_message = (
            result.error or f"Zernio a refusé la publication {platform}."
        )
        post.published_at = None

    db.commit()
    db.refresh(post)

    if local_status in {"published", "failed"} and post.project_id:
        rows = (
            db.query(PipelineRow)
            .filter(
                PipelineRow.user_id == post.user_id,
                PipelineRow.project_id == post.project_id,
                PipelineRow.status == PipelineStatus.PUBLISHING,
            )
            .all()
        )
        matched_rows = 0
        for row in rows:
            if (row.plateforme_cible or "").strip().lower() != platform:
                continue
            matched_rows += 1
            row.status = (
                PipelineStatus.PUBLISHED
                if local_status == "published"
                else PipelineStatus.FAILED
            )
            row.current_step = local_status
            row.published_url = result.post_url if local_status == "published" else None
            row.error_message = post.error_message
            row.updated_at = datetime.utcnow()
        if matched_rows and local_status == "published":
            project = db.query(Project).filter(Project.id == post.project_id).first()
            if project:
                project.status = WorkflowStatus.PUBLISHED
        db.commit()


def _serialize_zernio_connection(
    connection: Optional[ZernioTikTokConnection],
) -> Optional[Dict[str, Any]]:
    if connection is None:
        return None
    return {
        "id": str(connection.id),
        "profile_id": connection.profile_id,
        "account_id": connection.account_id,
        "tiktok_handle": connection.tiktok_handle,
        "display_name": connection.display_name,
        "scopes": connection.scopes or [],
        "connection_status": connection.connection_status,
        "creator_info": connection.creator_info,
        "creator_info_synced_at": (
            connection.creator_info_synced_at.isoformat()
            if connection.creator_info_synced_at
            else None
        ),
        "last_error": connection.last_error,
    }


@router.get("/oauth/init/{provider}", response_model=OAuthInitResponse)
async def initiate_oauth(
    provider: str,
    current_user: User = Depends(get_current_active_user)
):
    """
    Initialiser le flux OAuth pour un provider
    """
    if provider.strip().lower() == "linkedin":
        raise HTTPException(
            status_code=410,
            detail=(
                "La connexion LinkedIn directe est désactivée. "
                "Utilisez LinkedIn entreprise via Zernio dans /social."
            ),
        )
    try:
        oauth_data = await oauth_manager.initiate_oauth_flow(provider, str(current_user.id))
        
        return OAuthInitResponse(
            auth_url=oauth_data["auth_url"],
            state=oauth_data["state"],
            provider=oauth_data["provider"],
            code_verifier=oauth_data["code_verifier"]  # Envoyé au frontend pour être stocké en sessionStorage
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/oauth/callback")
async def handle_oauth_callback(
    callback_data: OAuthCallbackRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Gérer le callback OAuth
    """
    if callback_data.provider.strip().lower() == "linkedin":
        raise HTTPException(
            status_code=410,
            detail="Le callback LinkedIn direct est désactivé au profit de Zernio.",
        )
    import logging
    logging.info(f"OAuth Callback reçu:")
    logging.info(f"  Provider: {callback_data.provider}")
    logging.info(f"  Code: {callback_data.code[:10] if callback_data.code else 'None'}...")
    logging.info(f"  State: {callback_data.state}")
    logging.info(f"  Code Verifier: {callback_data.code_verifier[:10] if callback_data.code_verifier else 'None'}...")
    logging.info(f"  User ID: {current_user.id}")
    
    try:
        connection = await oauth_manager.handle_oauth_callback(
            provider_name=callback_data.provider,
            code=callback_data.code,
            state=callback_data.state,
            code_verifier=callback_data.code_verifier,
            user_id=str(current_user.id),
            db=db
        )
        
        return {
            "success": True,
            "message": f"Connexion {callback_data.provider} établie avec succès",
            "connection_id": str(connection.id)
        }
    except Exception as e:
        logging.error(f"Erreur OAuth callback: {str(e)}")
        raise HTTPException(status_code=400, detail=f"Erreur OAuth: {str(e)}")


@router.get("/connections", response_model=List[SocialConnection])
async def get_social_connections(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Récupérer les connexions sociales de l'utilisateur
    """
    connections = db.query(SocialOAuthConnection).filter(
        SocialOAuthConnection.user_id == current_user.id
    ).all()
    
    return [
        SocialConnection(
            id=str(conn.id),
            provider=conn.provider_name,
            provider_account_id=conn.provider_account_id,
            connection_status=conn.connection_status.value if hasattr(conn.connection_status, 'value') else str(conn.connection_status),
            created_at=conn.created_at.isoformat(),
            updated_at=conn.updated_at.isoformat()
        )
        for conn in connections
    ]


@router.delete("/connections/{provider}")
async def disconnect_social(
    provider: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Supprimer une connexion sociale
    """
    connection = db.query(SocialOAuthConnection).filter(
        SocialOAuthConnection.user_id == current_user.id,
        SocialOAuthConnection.provider_name == provider
    ).first()
    
    if not connection:
        raise HTTPException(status_code=404, detail="Connexion non trouvée")
    
    db.delete(connection)
    db.commit()
    
    return {"success": True, "message": f"Connexion {provider} supprimée"}


@router.post("/publish", response_model=PublishVideoResponse)
async def publish_video(
    request: PublishVideoRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Publier une vidéo sur les réseaux sociaux
    """
    import logging
    logging.info(f"📹 Publication demandée par utilisateur {current_user.id}")
    logging.info(f"📋 Request payload: {request.dict()}")
    
    try:
        # Vérifier que la vidéo existe et appartient à l'utilisateur
        # Essayer d'abord par UUID, puis par ID numérique
        video_version = None
        
        # Essayer par UUID d'abord
        try:
            video_version = db.query(VideoVersion).join(Project).filter(
                VideoVersion.uuid == request.video_version_id,
                Project.user_id == current_user.id
            ).first()
        except:
            pass
        
        # Si pas trouvé par UUID, essayer par ID numérique
        if not video_version:
            try:
                video_version = db.query(VideoVersion).join(Project).filter(
                    VideoVersion.id == int(request.video_version_id),
                    Project.user_id == current_user.id
                ).first()
            except ValueError:
                # Si ce n'est pas un nombre valide
                pass
        
        logging.info(f"🔍 Recherche vidéo: {request.video_version_id}")
        logging.info(f"📹 Vidéo trouvée: {video_version is not None}")
        if video_version:
            logging.info(f"📹 Vidéo ID: {video_version.id}, UUID: {video_version.uuid}")
        
        if not video_version:
            logging.error(f"❌ Vidéo non trouvée pour ID/UUID: {request.video_version_id}")
            raise HTTPException(status_code=404, detail="Vidéo non trouvée")
        
        if not video_version.video_url:
            logging.error(f"❌ Vidéo pas encore générée - video_url vide pour UUID: {request.video_version_id}")
            raise HTTPException(status_code=400, detail="Vidéo pas encore générée")
        
        logging.info(f"✅ Vidéo URL: {video_version.video_url}")

        # Défense en profondeur : une date de planification déjà passée est
        # neutralisée (publication immédiate) au lieu d'être transmise aux
        # plateformes, où elle serait rejetée. La règle métier est simple :
        # seule une date strictement future déclenche une planification.
        scheduled_at = request.scheduled_at
        if scheduled_at is not None:
            reference = scheduled_at
            if reference.tzinfo is None:
                reference = reference.replace(tzinfo=timezone.utc)
            if reference <= datetime.now(timezone.utc):
                logger.info(
                    "⏱️ scheduled_at déjà échu (%s) : bascule en publication immédiate",
                    scheduled_at.isoformat(),
                )
                scheduled_at = None

        if request.publication_mode == "REAL" and not request.real_publication_confirmed:
            raise HTTPException(
                status_code=400,
                detail="Confirmation explicite obligatoire avant toute publication réelle",
            )

        # Défense en profondeur : l'autorisation persistante est distincte de la
        # confirmation ponctuelle. Une requête réelle reste interdite tant que
        # l'utilisateur n'a pas explicitement activé REAL_ALLOWED dans Paramètres.
        if request.publication_mode == "REAL":
            video_settings = db.query(VideoSettings).filter(
                VideoSettings.user_id == current_user.id
            ).first()
            if not video_settings or video_settings.publication_mode != "REAL_ALLOWED":
                raise HTTPException(
                    status_code=403,
                    detail=(
                        "Les publications réelles sont désactivées. "
                        "Activez d'abord le mode réel autorisé dans Paramètres."
                    ),
                )

        # Préparer les données de publication
        post_data = {
            "title": request.title,
            "description": request.description,
            "privacy_level": request.privacy_level,
            "scheduled_at": scheduled_at,
            # Champs spécifiques TikTok
            "is_aigc": request.is_aigc,
            "source_mode": request.source_mode,
            "video_cover_timestamp_ms": request.video_cover_timestamp_ms,
        }
        
        # Une simulation est isolée des publishers réels : aucun token OAuth
        # n'est lu et aucune requête HTTP externe n'est exécutée.
        if request.publication_mode == "SIMULATION":
            posts = await social_simulation_service.simulate(
                user_id=str(current_user.id),
                video_version=video_version,
                platforms=request.platforms,
                post_data=post_data,
                db=db,
            )
            for post in posts:
                if post.provider_name == "linkedin":
                    post.provider_name = "linkedin_zernio"
            db.commit()
        else:
            logging.info(f"🚀 Publication réelle sur plateformes: {request.platforms}")
            normalized_platforms = [platform.strip().lower() for platform in request.platforms]
            posts = []

            # Toutes les vidéos TikTok réelles utilisent Zernio. Le publisher
            # OAuth historique reste utilisé pour les autres plateformes.
            if "tiktok" in normalized_platforms:
                if scheduled_at is not None:
                    posts.append(
                        pipeline_publication_service.schedule_tiktok_video(
                            user_id=str(current_user.id),
                            video_version=video_version,
                            post_data=post_data,
                            scheduled_at=scheduled_at,
                            db=db,
                        )
                    )
                else:
                    result = await pipeline_publication_service.publish_tiktok_video(
                        user_id=str(current_user.id),
                        video_version=video_version,
                        post_data=post_data,
                        db=db,
                    )
                    if result.social_post is None:
                        raise ValueError("Publication TikTok Zernio non confirmée")
                    posts.append(result.social_post)

            if "linkedin" in normalized_platforms:
                if scheduled_at is not None:
                    posts.append(
                        pipeline_publication_service.schedule_linkedin_video(
                            user_id=str(current_user.id),
                            video_version=video_version,
                            post_data=post_data,
                            scheduled_at=scheduled_at,
                            db=db,
                        )
                    )
                else:
                    result = await pipeline_publication_service.publish_linkedin_video(
                        user_id=str(current_user.id),
                        video_version=video_version,
                        post_data=post_data,
                        db=db,
                    )
                    if result.social_post is None:
                        raise ValueError("Publication LinkedIn Zernio non confirmée")
                    posts.append(result.social_post)

            legacy_platforms = [
                platform
                for platform in normalized_platforms
                if platform not in {"tiktok", "linkedin"}
            ]
            if legacy_platforms:
                posts.extend(
                    await social_publishing_manager.publish_to_platforms(
                        user_id=str(current_user.id),
                        video_version_id=request.video_version_id,
                        platforms=legacy_platforms,
                        post_data=post_data,
                        db=db,
                    )
                )
        
        logging.info(f"✅ Publication réussie - {len(posts)} posts créés")
        
        from app.models.enums import WorkflowStatus
        if video_version:
            project = db.query(Project).filter(Project.id == video_version.project_id).first()
            if project:
                # Ne jamais rétrograder un projet déjà publié : une republication
                # ou une planification ultérieure ne doit pas effacer cet état.
                # Une réponse asynchrone Zernio ``processing`` ne constitue pas
                # encore une publication finale ; le statut historique reste
                # alors inchangé. Les simulations et les autres plateformes
                # conservent le comportement existant.
                zernio_processing = (
                    request.publication_mode == "REAL"
                    and any(
                        post.provider_name in {"tiktok_zernio", "linkedin_zernio"}
                        and post.status == "processing"
                        for post in posts
                    )
                )
                if project.status != WorkflowStatus.PUBLISHED and not zernio_processing:
                    if scheduled_at:
                        project.status = WorkflowStatus.SCRIPT_VALIDATED
                    else:
                        project.status = WorkflowStatus.PUBLISHED
                    db.commit()
        
        response = PublishVideoResponse(
            success=True,
            publication_mode=request.publication_mode,
            posts=[
                {
                    "id": str(post.id),
                    "platform": post.provider_name,
                    "status": post.status,
                    "post_id": post.post_id,
                    "provider_post_id": post.post_id,
                    "post_url": post.post_url,
                    "error": post.error_message,
                    "published_at": post.published_at,
                    "publication_mode": request.publication_mode,
                }
                for post in posts
            ],
            message=(
                f"Simulation terminée sur {len(posts)} plateforme(s)"
                if request.publication_mode == "SIMULATION"
                else (
                    f"Publication confirmée sur {len(posts)} plateforme(s)"
                    if posts and all(post.status == "published" for post in posts)
                    else f"Publication envoyée, traitement en cours sur {len(posts)} plateforme(s)"
                )
            )
        )
        
        logging.info(f"📤 Response: {response.dict()}")
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"❌ Erreur publication: {str(e)}")
        import traceback
        logging.error(f"🔍 Traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=400, detail=f"Erreur de publication: {str(e)}")


@router.get("/posts", response_model=List[PostStatusResponse])
async def get_posts_status(
    video_version_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Récupérer le statut des publications
    """
    query = db.query(SocialPost).filter(SocialPost.user_id == current_user.id)
    
    if video_version_id:
        query = query.filter(SocialPost.video_version_id == video_version_id)
    
    posts = query.order_by(SocialPost.created_at.desc()).all()
    
    status_responses = []
    
    for post in posts:
        # TikTok Zernio se suit via l'API Zernio, et non via le publisher OAuth
        # historique. Cette consultation récupère notamment le lien TikTok final.
        if post.provider_name.strip().lower() in {"tiktok_zernio", "linkedin_zernio"}:
            await _refresh_zernio_post_status(post, db)
            status_responses.append(PostStatusResponse(
                post_id=str(post.id),
                provider_post_id=post.post_id,
                platform=post.provider_name,
                status=post.status,
                post_url=post.post_url,
                error=post.error_message,
                published_at=post.published_at,
            ))
            continue

        # Vérifier le statut actuel si nécessaire pour les publishers historiques.
        try:
            publisher = social_publishing_manager.get_publisher(post.provider_name)
            status_info = await publisher.check_post_status(post, db)
            
            status_responses.append(PostStatusResponse(
                post_id=str(post.id),
                platform=post.provider_name,
                status=status_info.get("status", post.status),
                post_url=status_info.get("post_url"),
                error=status_info.get("error"),
                published_at=post.published_at,
                tiktok_status=status_info.get("tiktok_status"),
                youtube_processing_status=status_info.get("youtube_processing_status"),
                youtube_privacy_status=status_info.get("youtube_privacy_status"),
            ))
        except Exception:
            # En cas d'erreur, retourner le statut connu
            status_responses.append(PostStatusResponse(
                post_id=str(post.id),
                provider_post_id=post.post_id,
                platform=post.provider_name,
                status=post.status,
                post_url=post.post_url,
                error=post.error_message,
                published_at=post.published_at
            ))
    
    return status_responses


@router.get("/posts/{post_id}/status", response_model=PostStatusResponse)
async def get_post_status(
    post_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Récupérer le statut détaillé d'une publication
    """
    post = db.query(SocialPost).filter(
        SocialPost.id == post_id,
        SocialPost.user_id == current_user.id
    ).first()
    
    if not post:
        raise HTTPException(status_code=404, detail="Publication non trouvée")
    
    if post.provider_name.strip().lower() in {"tiktok_zernio", "linkedin_zernio"}:
        await _refresh_zernio_post_status(post, db)
        return PostStatusResponse(
            post_id=str(post.id),
            provider_post_id=post.post_id,
            platform=post.provider_name,
            status=post.status,
            post_url=post.post_url,
            error=post.error_message,
            published_at=post.published_at,
        )

    try:
        publisher = social_publishing_manager.get_publisher(post.provider_name)
        status_info = await publisher.check_post_status(post, db)
        
        return PostStatusResponse(
            post_id=str(post.id),
            provider_post_id=post.post_id,
            platform=post.provider_name,
            status=status_info.get("status", post.status),
            post_url=status_info.get("post_url"),
            error=status_info.get("error"),
            published_at=post.published_at,
            tiktok_status=status_info.get("tiktok_status"),
            youtube_processing_status=status_info.get("youtube_processing_status"),
            youtube_privacy_status=status_info.get("youtube_privacy_status"),
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Erreur de vérification: {str(e)}")


@router.get("/tiktok/creator-info")
async def get_tiktok_creator_info(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Récupérer les infos du créateur TikTok connecté.
    
    Retourne les options de privacy disponibles, la durée max de vidéo,
    et les paramètres du créateur (duet, stitch, commentaires).
    Utile pour le frontend avant publication.
    """
    # Récupérer la connexion TikTok quel que soit son statut affiché : un jeton
    # marqué EXPIRED reste exploitable grâce à son refresh token. Seules les
    # connexions révoquées définitivement exigent une reconnexion.
    connection = oauth_manager.get_publishable_connection(
        current_user.id, "tiktok", db=db
    )

    if not connection:
        raise HTTPException(
            status_code=404,
            detail="Aucune connexion TikTok active. Veuillez vous connecter d'abord."
        )
    
    try:
        tiktok_publisher = social_publishing_manager.get_publisher("tiktok")
        creator_info = await tiktok_publisher.get_creator_info(connection, db)
        
        return {
            "success": True,
            "creator_info": {
                "username": creator_info.get("creator_username", ""),
                "nickname": creator_info.get("creator_nickname", ""),
                "avatar_url": creator_info.get("creator_avatar_url", ""),
                "privacy_level_options": creator_info.get("privacy_level_options", ["SELF_ONLY"]),
                "comment_disabled": creator_info.get("comment_disabled", False),
                "duet_disabled": creator_info.get("duet_disabled", False),
                "stitch_disabled": creator_info.get("stitch_disabled", False),
                "max_video_post_duration_sec": creator_info.get("max_video_post_duration_sec", 300)
            }
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Erreur TikTok: {str(e)}")


@router.get("/youtube/channel-info")
async def get_youtube_channel_info(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Récupérer les infos de la chaîne YouTube connectée.

    Retourne title, description, custom_url, thumbnail, statistiques.
    Utile pour le frontend avant publication.
    """
    import logging
    logging.info(f"get_youtube_channel_info - User ID: {current_user.id}")
    
    # Le statut affiché n'est pas un critère d'exclusion : une connexion
    # marquée EXPIRED possède un refresh token encore valide, et
    # get_channel_info renouvelle le jeton avant l'appel. Filtrer sur
    # « CONNECTED » empêchait d'afficher la chaîne et donc de constater que la
    # connexion était réparable. Seule une révocation explicite est écartée.
    connection = db.query(SocialOAuthConnection).filter(
        SocialOAuthConnection.user_id == current_user.id,
        SocialOAuthConnection.provider_name == "youtube",
    ).first()

    if not connection:
        logging.warning(f"Aucune connexion YouTube trouvée pour l'utilisateur {current_user.id}")
        raise HTTPException(
            status_code=404,
            detail="Aucune connexion YouTube active. Veuillez vous connecter d'abord."
        )

    if (connection.connection_status or "").upper() == "REVOKED":
        raise HTTPException(
            status_code=403,
            detail="Accès YouTube révoqué. Veuillez reconnecter le compte."
        )

    try:
        logging.info(f"Tentative de récupération des infos de la chaîne YouTube...")
        youtube_publisher = social_publishing_manager.get_publisher("youtube")
        channel_info = await youtube_publisher.get_channel_info(connection, db)
        
        logging.info(f"Infos de chaîne YouTube récupérées avec succès: {channel_info.get('title', 'N/A')}")
        
        return {
            "success": True,
            "channel_info": channel_info,
        }
    except Exception as e:
        logging.error(f"Erreur lors de la récupération des infos de la chaîne YouTube: {str(e)}")
        import traceback
        logging.error(f"Traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=400, detail=f"Erreur YouTube: {str(e)}")


@router.get("/providers/info")
async def get_providers_info():
    """
    Récupérer les informations sur les providers supportés
    """
    return {
        "providers": {
            "tiktok": {
                "name": "TikTok",
                "description": "Publication directe avec Content Posting API v2",
                "features": [
                    "video_upload", 
                    "direct_post", 
                    "status_tracking", 
                    "file_upload",
                    "pull_from_url",
                    "ai_content_label"
                ],
                "limitations": [
                    "Audit requis pour publication publique",
                    "Limité à 5 utilisateurs/jour (non-audité)",
                    "Contenu forcé en privé (non-audité)",
                    "6 requêtes/min par access_token",
                    "Upload URL valide 1 heure"
                ],
                "privacy_options": [
                    "PUBLIC_TO_EVERYONE", 
                    "MUTUAL_FOLLOW_FRIENDS",
                    "FOLLOWER_OF_CREATOR",
                    "SELF_ONLY"
                ],
                "source_modes": ["PULL_FROM_URL", "FILE_UPLOAD"],
                "max_video_size_bytes": 4 * 1024 * 1024 * 1024,  # 4 GB
                "supported_formats": ["MP4 (H.264)", "QuickTime", "WebM"]
            },
            "linkedin": {
                "name": "LinkedIn",
                "description": "Publication sur profil personnel avec Share on LinkedIn",
                "features": ["video_upload", "multipart_upload", "immediate_post"],
                "limitations": [
                    "Upload par chunks requis",
                    "Taille max: 500MB",
                    "Durée: 3s - 30min"
                ],
                "privacy_options": ["PUBLIC", "PRIVATE"]
            },
            "youtube": {
                "name": "YouTube",
                "description": "Publication avec YouTube Data API v3 (upload résumable)",
                "features": [
                    "video_upload",
                    "resumable_upload",
                    "scheduled_post",
                    "channel_info",
                    "status_tracking"
                ],
                "limitations": [
                    "Audit requis pour publication publique (non-vérifié → vidéo privée)",
                    "Quota: ~100 unités/vidéo (déc. 2025) — 10 000 unités/jour par défaut",
                    "Taille max: 256 GB",
                    "publishAt requiert privacyStatus=private",
                    "La vidéo ne peut pas avoir été publiée pour être planifiée"
                ],
                "privacy_options": ["public", "private", "unlisted"],
                "scheduling": {
                    "supported": True,
                    "method": "publishAt + privacyStatus=private",
                    "note": "Si publishAt est dans le passé, publication immédiate"
                }
            }
        }
    }


@router.post("/generate-caption", response_model=GenerateCaptionResponse)
async def generate_caption(
    request: GenerateCaptionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Générer une légende pour une vidéo en utilisant GPT-4o mini
    """
    try:
        # Récupérer la version vidéo
        video_version = db.query(VideoVersion).filter(
            VideoVersion.id == request.video_version_id,
            VideoVersion.project.has(Project.user_id == current_user.id)
        ).first()
        
        if not video_version:
            raise HTTPException(status_code=404, detail="Vidéo non trouvée")
        
        # Récupérer le projet pour accéder au script
        project = db.query(Project).filter(Project.id == video_version.project_id).first()
        if not project:
            raise HTTPException(status_code=404, detail="Projet non trouvé")
            
        from app.models.script_version import ScriptVersion
        script_version = db.query(ScriptVersion).filter(
            ScriptVersion.project_id == project.id,
            ScriptVersion.is_validated == True
        ).order_by(ScriptVersion.version.desc()).first()
        
        if not script_version:
            # Fallback to the latest script if none is validated
            script_version = db.query(ScriptVersion).filter(
                ScriptVersion.project_id == project.id
            ).order_by(ScriptVersion.version.desc()).first()
            
        if not script_version or not script_version.content:
            raise HTTPException(status_code=404, detail="Script non trouvé")
        
        # Utiliser OpenAI GPT-4o mini pour générer la légende
        try:
            # Utiliser le service IA existant qui utilise déjà GPT-4o-mini
            caption = await ai_service.generate_post(
                script_content=script_version.content,
                platform=request.platform or "tiktok",  # Adapté au réseau visé
                style="engaging"
            )
        except Exception as e:
            import logging
            logging.error(f"Erreur génération légende: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Erreur lors de la génération de la légende: {str(e)}")

        # Séparer le texte et les hashtags renvoyés par l'IA. Les hashtags déjà
        # validés par l'utilisateur sont prioritaires : la génération ne doit
        # jamais détruire un travail existant.
        from app.services.publication_draft import split_caption

        generated_text, generated_hashtags = split_caption(caption)
        hashtags = (request.hashtags or "").strip() or generated_hashtags

        return GenerateCaptionResponse(
            caption=generated_text.strip(),
            hashtags=hashtags,
            success=True
        )
        
    except HTTPException:
        raise
    except Exception as e:
        import logging
        logging.error(f"Erreur génération légende: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Erreur lors de la génération de la légende: {str(e)}")



@router.get("/publication-draft", response_model=PublicationDraftResponse)
async def get_publication_draft(
    project_id: str = Query(..., description="Identifiant du projet"),
    video_version_id: Optional[str] = Query(
        None, description="Version vidéo ciblée (optionnel)"
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Retourne le brouillon de publication pré-rempli d'un projet.

    Ce endpoint alimente la page Publication avec :

    - la légende et les hashtags **déjà générés** lors de la production
      (``pipeline_rows.caption`` puis ``generation_params.extracted_terms``),
    - le type de publication (``video`` ou ``message_linkedin``) afin que
      l'interface s'adapte,
    - la vidéo associée et la plateforme cible,
    - les limites de caractères par réseau,
    - l'historique des publications existantes.

    Codes retour :
    - **200** : Brouillon calculé.
    - **404** : Projet introuvable pour cet utilisateur.
    """
    from app.services.publication_draft import build_publication_draft

    project = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == current_user.id,
    ).first()

    if not project:
        raise HTTPException(status_code=404, detail="Projet non trouvé")

    return build_publication_draft(db, project, video_version_id=video_version_id)


# ---------------------------------------------------------------------------
# Endpoints OAuth Facebook dédiés
# ---------------------------------------------------------------------------

@router.get("/oauth/init/facebook", response_model=OAuthInitResponse)
async def initiate_oauth_facebook(
    current_user: User = Depends(get_current_active_user)
):
    """
    Initialiser le flux OAuth Facebook.

    Génère l'URL d'autorisation Facebook permettant à l'utilisateur de
    connecter sa Page Facebook à CamerFlow.

    Codes retour :
    - **200** : URL d'autorisation générée avec succès.
    - **400** : Erreur de configuration ou provider non disponible.

    Requirement 11.3
    """
    try:
        oauth_data = await oauth_manager.initiate_oauth_flow("facebook", str(current_user.id))

        return OAuthInitResponse(
            auth_url=oauth_data["auth_url"],
            state=oauth_data["state"],
            provider=oauth_data["provider"],
            code_verifier=oauth_data["code_verifier"],
        )
    except Exception as e:
        logger.error(f"Erreur initiation OAuth Facebook : {e}")
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/oauth/callback/facebook")
async def handle_oauth_callback_facebook(
    callback_data: OAuthCallbackRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Gérer le callback OAuth Facebook.

    Échange le code d'autorisation contre un token d'accès Facebook,
    chiffre le token et le stocke dans `social_oauth_connections`.

    Corps de la requête :
    - `provider` : Doit être `"facebook"`.
    - `code`     : Code renvoyé par Facebook après consentement utilisateur.
    - `state`    : Valeur anti-CSRF générée lors de l'initialisation.
    - `code_verifier` : Champ requis par le schéma (non utilisé par Facebook).

    Codes retour :
    - **200** : Connexion Facebook établie avec succès.
    - **400** : Erreur lors de l'échange du code ou du stockage du token.

    Requirement 11.3
    """
    logger.info("OAuth Callback Facebook reçu — user_id=%s", current_user.id)

    try:
        connection = await oauth_manager.handle_oauth_callback(
            provider_name="facebook",
            code=callback_data.code,
            state=callback_data.state,
            code_verifier=callback_data.code_verifier,
            user_id=str(current_user.id),
            db=db,
        )

        return {
            "success": True,
            "message": "Connexion Facebook établie avec succès",
            "connection_id": str(connection.id),
        }
    except Exception as e:
        logger.error("Erreur OAuth callback Facebook : %s", e)
        raise HTTPException(status_code=400, detail=f"Erreur OAuth Facebook : {str(e)}")


# Endpoint pour le redirect OAuth (optionnel)
@router.get("/oauth/redirect/{provider}")
async def oauth_redirect(
    provider: str,
    code: str = Query(...),
    state: str = Query(...),
    db: Session = Depends(get_db)
):
    """
    Endpoint de redirect OAuth (alternative au POST callback)
    """
    try:
        # TODO: Récupérer le code_verifier depuis la session/temp storage
        # Pour l'instant, retourner une erreur
        raise HTTPException(
            status_code=400, 
            detail="Utilisez le endpoint POST /oauth/callback avec le code_verifier"
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Erreur OAuth redirect: {str(e)}")
