"""
Endpoints API pour LinkedIn.
Authentification OAuth2, upload vidéo et publication sur LinkedIn.
Génère les URLs d'authentification, traite les callbacks et
publie du contenu vidéo avec métadonnées.
"""

from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from typing import Dict, Any, Optional
from pydantic import BaseModel

from app.api.deps import get_current_user, get_db, get_oauth_service
from app.services.oauth_service import oauth_manager
from app.services.linkedin_video_service import linkedin_video_service
from app.models.user import User
from app.models.social_oauth import SocialOAuthConnection
from app.models.video_version import VideoVersion
from app.core.config import settings

router = APIRouter(prefix="/linkedin", tags=["linkedin"])


# Pydantic Models
class LinkedInAuthRequest(BaseModel):
    """Modèle pour la demande d'authentification LinkedIn"""
    redirect_uri: Optional[str] = None


class LinkedInVideoPublishRequest(BaseModel):
    """Modèle pour la publication vidéo LinkedIn"""
    video_version_id: str
    title: str
    description: str
    owner_type: Optional[str] = "person"  # "person" ou "organization"
    visibility: Optional[str] = "PUBLIC"  # "PUBLIC" ou "CONNECTIONS"


class LinkedInPostResponse(BaseModel):
    """Modèle de réponse pour la publication"""
    success: bool
    post_id: Optional[str] = None
    video_urn: Optional[str] = None
    permalink: Optional[str] = None
    published_at: Optional[str] = None
    error: Optional[str] = None


@router.get("/auth/url")
async def get_linkedin_auth_url(
    redirect_uri: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    oauth_service = Depends(get_oauth_service)
) -> Dict[str, str]:
    """
    Générer l'URL d'authentification LinkedIn
    
    Args:
        redirect_uri: URI de redirection optionnel
        current_user: Utilisateur authentifié
        oauth_service: Service OAuth
        
    Returns:
        Dict avec l'URL d'authentification
    """
    try:
        # Utiliser l'URI de redirection fournie ou celle par défaut
        final_redirect_uri = redirect_uri or settings.OAUTH_REDIRECT_URI
        
        # Générer l'URL d'authentification LinkedIn
        auth_url = await oauth_service.get_auth_url(
            provider_name="linkedin",
            redirect_uri=final_redirect_uri,
            user_id=current_user.id
        )
        
        return {"auth_url": auth_url}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur génération URL LinkedIn: {str(e)}")


@router.post("/auth/callback")
async def linkedin_auth_callback(
    code: str,
    state: str,
    db: Session = Depends(get_db),
    oauth_service = Depends(get_oauth_service)
) -> Dict[str, Any]:
    """
    Gérer le callback OAuth LinkedIn
    
    Args:
        code: Code d'autorisation LinkedIn
        state: Parameter d'état pour sécurité
        db: Session base de données
        oauth_service: Service OAuth
        
    Returns:
        Dict avec résultat de l'authentification
    """
    try:
        # Échanger le code contre un token d'accès
        token_data = await oauth_service.handle_callback(
            provider_name="linkedin",
            code=code,
            state=state,
            db=db
        )
        
        return {
            "success": True,
            "message": "Connexion LinkedIn réussie",
            "user_info": token_data.get("user_info", {})
        }
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Erreur authentification LinkedIn: {str(e)}")


@router.get("/connections")
async def get_linkedin_connections(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Lister les connexions LinkedIn de l'utilisateur
    
    Args:
        current_user: Utilisateur authentifié
        db: Session base de données
        
    Returns:
        Dict avec la liste des connexions
    """
    try:
        connections = db.query(SocialOAuthConnection).filter(
            SocialOAuthConnection.user_id == current_user.id,
            SocialOAuthConnection.provider_name == "linkedin"
        ).all()
        
        return {
            "success": True,
            "connections": [
                {
                    "id": conn.id,
                    "platform": conn.provider_name,
                    "created_at": conn.created_at.isoformat(),
                    "expires_at": conn.expires_at.isoformat() if conn.expires_at else None,
                    "is_active": conn.is_active(),
                    "user_info": conn.user_info or {}
                }
                for conn in connections
            ]
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur récupération connexions: {str(e)}")


@router.delete("/connections/{connection_id}")
async def delete_linkedin_connection(
    connection_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> Dict[str, str]:
    """
    Supprimer une connexion LinkedIn
    
    Args:
        connection_id: ID de la connexion
        current_user: Utilisateur authentifié
        db: Session base de données
        
    Returns:
        Dict avec résultat de la suppression
    """
    try:
        connection = db.query(SocialOAuthConnection).filter(
            SocialOAuthConnection.id == connection_id,
            SocialOAuthConnection.user_id == current_user.id,
            SocialOAuthConnection.provider_name == "linkedin"
        ).first()
        
        if not connection:
            raise HTTPException(status_code=404, detail="Connexion LinkedIn non trouvée")
        
        db.delete(connection)
        db.commit()
        
        return {"success": True, "message": "Connexion LinkedIn supprimée"}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur suppression connexion: {str(e)}")


@router.post("/video/upload", response_model=LinkedInPostResponse)
async def upload_and_publish_video(
    request: LinkedInVideoPublishRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> LinkedInPostResponse:
    """
    Uploader et publier une vidéo sur LinkedIn
    
    Args:
        request: Données de publication vidéo
        background_tasks: Tâches de fond
        current_user: Utilisateur authentifié
        db: Session base de données
        
    Returns:
        Résultat de la publication
    """
    try:
        # 1. Récupérer la connexion LinkedIn active
        connection = db.query(SocialOAuthConnection).filter(
            SocialOAuthConnection.user_id == current_user.id,
            SocialOAuthConnection.provider_name == "linkedin",
            SocialOAuthConnection.is_active == True
        ).first()
        
        if not connection:
            raise HTTPException(status_code=400, detail="Aucune connexion LinkedIn active trouvée")
        
        # 2. Récupérer la version vidéo
        video_version = db.query(VideoVersion).filter(
            VideoVersion.id == request.video_version_id,
            VideoVersion.user_id == current_user.id
        ).first()
        
        if not video_version:
            raise HTTPException(status_code=404, detail="Version vidéo non trouvée")
        
        # 3. Exécuter le workflow de publication
        result = await linkedin_video_service.complete_video_publish_workflow(
            connection=connection,
            video_version=video_version,
            title=request.title,
            description=request.description,
            db=db
        )
        
        if result["success"]:
            return LinkedInPostResponse(
                success=True,
                post_id=result.get("post_id"),
                video_urn=result.get("video_urn"),
                permalink=result.get("permalink"),
                published_at=result.get("published_at")
            )
        else:
            return LinkedInPostResponse(
                success=False,
                error=result.get("error", "Erreur inconnue")
            )
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur publication vidéo: {str(e)}")


@router.get("/video/status/{video_urn}")
async def get_video_upload_status(
    video_urn: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Vérifier le statut d'upload d'une vidéo
    
    Args:
        video_urn: URN de la vidéo
        current_user: Utilisateur authentifié
        db: Session base de données
        
    Returns:
        Statut de l'upload
    """
    try:
        # Récupérer la connexion LinkedIn active
        connection = db.query(SocialOAuthConnection).filter(
            SocialOAuthConnection.user_id == current_user.id,
            SocialOAuthConnection.provider_name == "linkedin",
            SocialOAuthConnection.is_active == True
        ).first()
        
        if not connection:
            raise HTTPException(status_code=400, detail="Aucune connexion LinkedIn active trouvée")
        
        # Récupérer le token d'accès
        access_token = await oauth_manager.get_valid_token("linkedin", current_user.id, db)
        
        # Vérifier le statut de la vidéo
        # TODO: Implémenter la vérification de statut avec l'API LinkedIn
        
        return {
            "success": True,
            "video_urn": video_urn,
            "status": "PROCESSING",  # Placeholder
            "message": "Upload en cours"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur vérification statut: {str(e)}")


@router.get("/posts/{post_id}")
async def get_post_details(
    post_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Récupérer les détails d'un post LinkedIn
    
    Args:
        post_id: ID du post LinkedIn
        current_user: Utilisateur authentifié
        db: Session base de données
        
    Returns:
        Détails du post
    """
    try:
        # Récupérer la connexion LinkedIn active
        connection = db.query(SocialOAuthConnection).filter(
            SocialOAuthConnection.user_id == current_user.id,
            SocialOAuthConnection.provider_name == "linkedin",
            SocialOAuthConnection.is_active == True
        ).first()
        
        if not connection:
            raise HTTPException(status_code=400, detail="Aucune connexion LinkedIn active trouvée")
        
        # Récupérer le token d'accès
        access_token = await oauth_manager.get_valid_token("linkedin", current_user.id, db)
        
        # Récupérer les détails du post
        permalink = await linkedin_video_service.get_post_permalink(access_token, post_id)
        
        return {
            "success": True,
            "post_id": post_id,
            "permalink": permalink,
            "status": "PUBLISHED"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur récupération post: {str(e)}")


@router.post("/test-connection")
async def test_linkedin_connection(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Tester la connexion LinkedIn
    
    Args:
        current_user: Utilisateur authentifié
        db: Session base de données
        
    Returns:
        Résultat du test de connexion
    """
    try:
        # Récupérer la connexion LinkedIn active
        connection = db.query(SocialOAuthConnection).filter(
            SocialOAuthConnection.user_id == current_user.id,
            SocialOAuthConnection.provider_name == "linkedin",
            SocialOAuthConnection.is_active == True
        ).first()
        
        if not connection:
            return {
                "success": False,
                "message": "Aucune connexion LinkedIn active trouvée"
            }
        
        # Tester le token
        access_token = await oauth_manager.get_valid_token("linkedin", current_user.id, db)
        
        # Tester l'API LinkedIn
        user_info = await linkedin_video_service.get_person_id(access_token)
        
        return {
            "success": True,
            "message": "Connexion LinkedIn fonctionnelle",
            "user_id": user_info
        }
        
    except Exception as e:
        return {
            "success": False,
            "message": f"Erreur connexion LinkedIn: {str(e)}"
        }
