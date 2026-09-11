"""
Endpoints API pour OAuth et publication sociale
"""

from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from typing import Dict, Any, List, Optional, Literal
from pydantic import BaseModel

from app.core.db import get_db
from app.api.deps import get_current_active_user
from app.models.user import User
from app.models.social_oauth import SocialOAuthConnection, SocialPost
from app.models.video_version import VideoVersion
from app.models.project import Project
from app.models.video_settings import VideoSettings
from app.services.oauth_service import oauth_manager
from app.services.social_publishing import social_publishing_manager
from app.services.social_simulation import social_simulation_service
from app.services.ai_service import ai_service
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


@router.get("/oauth/init/{provider}", response_model=OAuthInitResponse)
async def initiate_oauth(
    provider: str,
    current_user: User = Depends(get_current_active_user)
):
    """
    Initialiser le flux OAuth pour un provider
    """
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
        else:
            logging.info(f"🚀 Publication réelle sur plateformes: {request.platforms}")
            posts = await social_publishing_manager.publish_to_platforms(
                user_id=str(current_user.id),
                video_version_id=request.video_version_id,
                platforms=request.platforms,
                post_data=post_data,
                db=db
            )
        
        logging.info(f"✅ Publication réussie - {len(posts)} posts créés")
        
        from app.models.enums import WorkflowStatus
        if video_version and request.publication_mode == "REAL":
            project = db.query(Project).filter(Project.id == video_version.project_id).first()
            if project:
                # Ne jamais rétrograder un projet déjà publié : une republication
                # ou une planification ultérieure ne doit pas effacer cet état.
                if project.status != WorkflowStatus.PUBLISHED:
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
                    "post_url": post.post_url,
                    "publication_mode": request.publication_mode,
                }
                for post in posts
            ],
            message=(
                f"Simulation terminée sur {len(posts)} plateforme(s)"
                if request.publication_mode == "SIMULATION"
                else f"Vidéo publiée sur {len(posts)} plateforme(s)"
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
        # Vérifier le statut actuel si nécessaire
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
    
    try:
        publisher = social_publishing_manager.get_publisher(post.provider_name)
        status_info = await publisher.check_post_status(post, db)
        
        return PostStatusResponse(
            post_id=str(post.id),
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
    # Vérifier la connexion TikTok
    connection = db.query(SocialOAuthConnection).filter(
        SocialOAuthConnection.user_id == current_user.id,
        SocialOAuthConnection.provider_name == "tiktok",
        SocialOAuthConnection.connection_status == "CONNECTED"
    ).first()
    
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
    
    connection = db.query(SocialOAuthConnection).filter(
        SocialOAuthConnection.user_id == current_user.id,
        SocialOAuthConnection.provider_name == "youtube",
        SocialOAuthConnection.connection_status == "CONNECTED",
    ).first()

    if not connection:
        logging.warning(f"Aucune connexion YouTube trouvée pour l'utilisateur {current_user.id}")
        raise HTTPException(
            status_code=404,
            detail="Aucune connexion YouTube active. Veuillez vous connecter d'abord."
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
