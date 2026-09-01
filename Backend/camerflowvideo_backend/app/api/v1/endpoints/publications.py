"""
Endpoints API pour la gestion du cycle de vie des publications sur les réseaux sociaux.
Permet d'historiser les partages, de suivre leur statut (PUBLISHED, SCHEDULED, FAILED)
et de consulter les statistiques par vidéo ou par plateforme.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
from app.core.db import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.crud.publication import (
    create_publication, get_publication, get_publications_by_video,
    get_publications_by_platform, update_publication, delete_publication,
    get_publications
)
from app.crud.video_version import get_video_version
from app.crud.project import get_project
from app.schemas.publication import (
    PublicationCreate, PublicationResponse, PublicationUpdate,
    PublicationPaginatedResponse
)

router = APIRouter()

@router.get("/", response_model=PublicationPaginatedResponse)
def list_publications(
    project_id: Optional[str] = None,
    status: Optional[str] = None,
    platform: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    limit: int = 10,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Récupère une liste paginée de toutes les publications de l'utilisateur.
    Offre des filtres par projet, par état (ex: PUBLISHED) ou par réseau social.
    """
    skip = (page - 1) * limit
    items, total = get_publications(
        db, 
        user_id=current_user.id,
        project_id=project_id,
        status=status,
        platform=platform,
        search=search,
        skip=skip,
        limit=limit
    )
    return {
        "items": items,
        "total": total,
        "page": page,
        "limit": limit
    }

@router.post("/", response_model=PublicationResponse)
def create_publication_endpoint(
    publication: PublicationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Enregistre une nouvelle intention de publication ou un historique de partage.
    Vérifie que l'utilisateur est bien le propriétaire de la vidéo concernée.
    """
    # Validation de l'existence de la vidéo
    video_version = get_video_version(db, publication.video_version_id)
    if not video_version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="La vidéo spécifiée n'existe pas."
        )
    
    # Sécurité : Vérifier le lien avec le projet de l'utilisateur
    project = get_project(db, video_version.project_id, current_user.id)
    if not project:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Accès interdit à cette ressource vidéo."
        )
    
    return create_publication(db, publication)

@router.get("/video/{video_version_id}", response_model=List[PublicationResponse])
def get_publications_by_video_endpoint(
    video_version_id: int,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Liste tous les partages effectués pour une version spécifique d'une vidéo.
    Permet de voir sur quels réseaux une vidéo a été diffusée.
    """
    video_version = get_video_version(db, video_version_id)
    if not video_version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Version vidéo introuvable."
        )
    
    project = get_project(db, video_version.project_id, current_user.id)
    if not project:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permissions insuffisantes pour consulter ces publications."
        )
    
    return get_publications_by_video(db, video_version_id, skip=skip, limit=limit)

@router.get("/platform/{platform}", response_model=List[PublicationResponse])
def get_publications_by_platform_endpoint(
    platform: str,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Récupère les publications filtrées par plateforme (ex: youtube, linkedin).
    """
    # Note: En production, on filtre généralement par user_id pour garantir la confidentialité
    return get_publications_by_platform(db, platform, skip=skip, limit=limit)

@router.get("/{publication_id}", response_model=PublicationResponse)
def get_publication_endpoint(
    publication_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Consulte les détails d'une publication spécifique (URL externe, nombre de vues, etc.).
    """
    publication = get_publication(db, publication_id)
    if not publication:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Fiche de publication non trouvée."
        )
    
    # Vérification de sécurité via le projet parent
    video_version = get_video_version(db, publication.video_version_id)
    if video_version:
        project = get_project(db, video_version.project_id, current_user.id)
        if not project:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Accès non autorisé."
            )
    
    return publication

@router.put("/{publication_id}", response_model=PublicationResponse)
def update_publication_endpoint(
    publication_id: str,
    publication_update: PublicationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Met à jour les informations d'une publication, comme son statut ou son ID externe.
    Utilisé par les tâches de fond pour confirmer le succès du partage.
    """
    publication = get_publication(db, publication_id)
    if not publication:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Publication introuvable."
        )
    
    video_version = get_video_version(db, publication.video_version_id)
    if not video_version:
        raise HTTPException(status_code=404, detail="Vidéo source non trouvée.")
    
    project = get_project(db, video_version.project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permission refusée.")
    
    return update_publication(db, publication_id, publication_update)

@router.delete("/{publication_id}")
def delete_publication_endpoint(
    publication_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Supprime l'historique d'une publication de la base de données.
    Attention : Cela ne supprime pas forcément le post sur le réseau social réel.
    """
    publication = get_publication(db, publication_id)
    if not publication:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inconnu.")
    
    video_version = get_video_version(db, publication.video_version_id)
    if not video_version:
        raise HTTPException(status_code=404, detail="Séquence introuvable.")
    
    project = get_project(db, video_version.project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=403, detail="Opération interdite.")
    
    success = delete_publication(db, publication_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erreur technique lors du retrait."
        )
    
    return {"message": "Publication retirée de l'historique."}
