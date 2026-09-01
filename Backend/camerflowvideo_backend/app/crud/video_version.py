"""
Opérations CRUD pour la gestion des versions de vidéos générées.
Assure le suivi des fichiers MP4, de leur état de rendu et de leur stockage (MinIO).
"""
from sqlalchemy.orm import Session
from typing import List, Optional
from app.models.video_version import VideoVersion
from app.schemas.video_version import VideoVersionCreate, VideoVersionUpdate

def create_video_version(db: Session, video_data: VideoVersionCreate) -> VideoVersion:
    """
    Crée une nouvelle version de vidéo pour un projet.
    Stocke les métadonnées techniques (job_id, provider, bucket, etc.).
    """
    db_video = VideoVersion(
        project_id=video_data.project_id,
        version=video_data.version,
        video_url=video_data.video_url,
        job_id=video_data.job_id,
        status=video_data.status,
        provider=video_data.provider,
        metadata_json=video_data.metadata_json,
        bucket_name=video_data.bucket_name,
        file_size=video_data.file_size,
        content_type=video_data.content_type,
        data=video_data.data
    )
    db.add(db_video)
    db.commit()
    db.refresh(db_video)
    return db_video

def get_video_version(db: Session, video_id: int) -> Optional[VideoVersion]:
    """Récupère une version vidéo par son identifiant numérique interne (ID)."""
    return db.query(VideoVersion).filter(VideoVersion.id == video_id).first()

def get_video_version_by_uuid(db: Session, video_uuid: str) -> Optional[VideoVersion]:
    """Récupère une version vidéo par son identifiant unique public (UUID)."""
    return db.query(VideoVersion).filter(VideoVersion.uuid == video_uuid).first()

def get_video_versions_by_project(db: Session, project_id: str, skip: int = 0, limit: int = 100) -> List[VideoVersion]:
    """Liste toutes les versions de vidéos produites pour un projet spécifique."""
    return db.query(VideoVersion).filter(VideoVersion.project_id == project_id).offset(skip).limit(limit).all()

def get_latest_video_version(db: Session, project_id: str) -> Optional[VideoVersion]:
    """Extrait la version la plus récente (numéro de version le plus élevé) pour un projet."""
    return db.query(VideoVersion).filter(VideoVersion.project_id == project_id).order_by(VideoVersion.version.desc()).first()

def get_all_video_versions(db: Session, skip: int = 0, limit: int = 100) -> List[VideoVersion]:
    """Récupère l'ensemble des vidéos du système avec support de la pagination."""
    return db.query(VideoVersion).offset(skip).limit(limit).all()

def update_video_version(db: Session, video_id: int, video_update: VideoVersionUpdate) -> Optional[VideoVersion]:
    """
    Met à jour les informations d'une vidéo.
    Utile pour actualiser le statut de rendu ou l'URL finale après génération.
    """
    db_video = get_video_version(db, video_id)
    if db_video:
        update_data = video_update.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_video, field, value)
        db.commit()
        db.refresh(db_video)
    return db_video

def delete_video_version(db: Session, video_id: int) -> bool:
    """Supprime une version de vidéo de la base de données."""
    db_video = get_video_version(db, video_id)
    if db_video:
        db.delete(db_video)
        db.commit()
        return True
    return False
