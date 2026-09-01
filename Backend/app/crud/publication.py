"""
Opérations CRUD pour la gestion de l'historique et de l'état des publications sociales.
Permet de suivre quels réseaux ont reçu quelle version de vidéo, avec quel statut.
"""
from sqlalchemy.orm import Session
from typing import List, Optional, Tuple
from sqlalchemy import or_
from app.models.publication import Publication
from app.models.video_version import VideoVersion
from app.models.project import Project
from app.schemas.publication import PublicationCreate, PublicationUpdate

def get_publications(
    db: Session, 
    user_id: str,
    project_id: Optional[str] = None,
    status: Optional[str] = None, 
    platform: Optional[str] = None, 
    search: Optional[str] = None,
    skip: int = 0, 
    limit: int = 100
) -> Tuple[List[Publication], int]:
    """
    Récupère une liste paginée des publications appartenant à un utilisateur.
    Supporte le filtrage par projet, statut, plateforme et recherche textuelle.
    """
    query = db.query(Publication).join(VideoVersion).join(Project).filter(Project.user_id == user_id)

    # Filtre par projet spécifique
    if project_id:
        query = query.filter(Project.id == project_id)
    
    # Filtre par statut (ex: PUBLISHED, FAILED)
    if status:
        query = query.filter(Publication.status == status)
    
    # Filtre par réseau social
    if platform:
        query = query.filter(Publication.platform == platform)
    
    # Recherche floue sur le nom ou la description du projet associé
    if search:
        query = query.filter(
            or_(
                Project.name.ilike(f"%{search}%"),
                Project.description.ilike(f"%{search}%")
            )
        )

    total = query.count()
    publications = query.order_by(Publication.scheduled_at.desc()).offset(skip).limit(limit).all()
    
    # Enrichissement manuel des objets avec des données complémentaires pour le frontend
    for pub in publications:
        try:
            pub.project_name = pub.video_version.project.name
            if pub.video_version.project.generation_params:
                pub.project_description = pub.video_version.project.generation_params.objective
            else:
                pub.project_description = None
        except AttributeError:
            pub.project_name = "Projet inconnu"
            pub.project_description = None
            
        # Initialisation de compteurs d'engagement (Mocks pour l'instant)
        pub.views = 0 
        pub.likes = 0

    return publications, total

def get_publication(db: Session, publication_id: str) -> Optional[Publication]:
    """Récupère le détail d'une publication par son identifiant unique."""
    return db.query(Publication).filter(Publication.id == publication_id).first()

def get_publications_by_video(db: Session, video_version_id: int, skip: int = 0, limit: int = 100) -> List[Publication]:
    """Récupère l'historique des publications pour une version vidéo spécifique."""
    return db.query(Publication).filter(Publication.video_version_id == video_version_id).offset(skip).limit(limit).all()

def get_publications_by_platform(db: Session, platform: str, skip: int = 0, limit: int = 100) -> List[Publication]:
    """Extrait toutes les publications effectuées sur une plateforme donnée."""
    return db.query(Publication).filter(Publication.platform == platform).offset(skip).limit(limit).all()

def create_publication(db: Session, publication: PublicationCreate) -> Publication:
    """Enregistre une nouvelle tentative ou planification de publication."""
    db_publication = Publication(**publication.dict())
    db.add(db_publication)
    db.commit()
    db.refresh(db_publication)
    return db_publication

def update_publication(db: Session, publication_id: str, publication_update: PublicationUpdate) -> Optional[Publication]:
    """Met à jour l'état d'une publication (ex: passage de pending à published)."""
    db_publication = get_publication(db, publication_id)
    if db_publication:
        update_data = publication_update.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_publication, field, value)
        db.commit()
        db.refresh(db_publication)
    return db_publication

def delete_publication(db: Session, publication_id: str) -> bool:
    """Supprime une entrée de l'historique des publications."""
    db_publication = get_publication(db, publication_id)
    if db_publication:
        db.delete(db_publication)
        db.commit()
        return True
    return False
