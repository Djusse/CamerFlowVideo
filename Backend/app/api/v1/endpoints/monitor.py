"""
Endpoints API pour la surveillance du système (Monitoring).
Permet de consulter l'état des services tiers, l'historique des opérations (logs) 
et les indicateurs clés de performance (KPI) du tableau de bord.
"""
from fastapi import APIRouter, Query, Depends
from typing import List, Optional
from sqlalchemy.orm import joinedload, Session
from sqlalchemy import func
import logging

from app.schemas.monitor import ServiceStatus, LogEntry, LogsResponse, DashboardStats
from app.services.monitor_service import monitor
from app.core.db import get_db
from app.api.deps import get_current_active_user
from app.models.user import User
from app.models.video_version import VideoVersion
from app.models.project import Project
from app.models.generation_params import GenerationParams
from app.models.publication import Publication
from app.models.script_version import ScriptVersion
from app.models.enums import PublishStatus, VideoStatus

logger = logging.getLogger(__name__)
router = APIRouter()

@router.get("/status", response_model=List[ServiceStatus])
async def get_services_status(db: Session = Depends(get_db)):
    """
    Interroge en temps réel tous les composants externes (MinIO, OpenAI, etc.).
    Retourne un bilan de santé (UP/DOWN) pour chaque service.
    """
    try:
        services_status = await monitor.get_all_services_status(db)
        return services_status
    except Exception as e:
        logger.error(f"Erreur lors de la récupération du statut des services: {e}")
        return []

@router.get("/logs", response_model=LogsResponse)
async def get_logs(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    search: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    step: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """
    Extrait l'activité récente du système en se basant sur les changements d'état des vidéos.
    Permet de filtrer par projet, niveau de gravité (INFO, WARN, ERROR) ou étape du workflow.
    """
    try:
        # Construction de la requête avec jointure sur le projet pour le filtrage par nom
        query = db.query(VideoVersion).join(Project)
        
        # --- Application des filtres ---
        if search:
            query = query.filter(Project.name.contains(search))
        
        if severity:
            if severity.upper() == "ERROR":
                query = query.filter(VideoVersion.status == "FAILED")
            elif severity.upper() == "WARNING":
                query = query.filter(VideoVersion.status.in_(["PROCESSING", "PENDING"]))
        
        if step:
            if step.lower() == "generation":
                query = query.filter(VideoVersion.job_id.isnot(None))
            elif step.lower() == "storage":
                query = query.filter(VideoVersion.bucket_name.isnot(None))
        
        # Pagination et tri par date décroissante
        videos = query.options(joinedload(VideoVersion.project)).order_by(VideoVersion.created_at.desc()).offset((page - 1) * limit).limit(limit).all()
        
        # --- Transformation des records DB en entrées de log lisibles ---
        logs = []
        for video in videos:
            project_name = video.project.name if video.project else f"Projet {video.project_id}"
            
            # Détermination de la sévérité
            if video.status == "FAILED":
                severity_level = "ERROR"
            elif video.status in ["PROCESSING", "PENDING"]:
                severity_level = "WARNING"
            else:
                severity_level = "INFO"
            
            # Catégorisation de l'étape technique
            if video.job_id and not video.video_url:
                step_name = "generation"
            elif video.video_url and video.bucket_name == "internal":
                step_name = "storage"
            elif video.video_url:
                step_name = "completed"
            else:
                step_name = "unknown"
            
            # Formulation du message explicatif
            if video.status == "FAILED":
                message = f"Échec critique du rendu vidéo pour {project_name}"
            elif video.status == "PROCESSING":
                message = f"Travail en cours chez le fournisseur pour {project_name}"
            elif video.status == "READY":
                message = f"Production terminée et disponible pour {project_name}"
            else:
                message = f"Opération {video.status} sur {project_name}"
            
            logs.append(LogEntry(
                id=str(video.id),
                timestamp=video.created_at.isoformat(),
                project_name=project_name,
                step=step_name,
                type="video_generation",
                severity=severity_level,
                message=message
            ))
        
        total = query.count()
        return LogsResponse(items=logs, total=total)
        
    except Exception as e:
        logger.error(f"Erreur de lecture des logs système : {e}")
        return LogsResponse(items=[], total=0)

@router.get("/stats", response_model=DashboardStats)
async def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Calcule les agrégats de données pour la vue d'accueil personnalisée.

    Toutes les métriques sont scopées à l'utilisateur authentifié via la chaîne
    ``Project.user_id`` (les publications passent par ``VideoVersion -> Project``).
    """
    user_id = current_user.id

    # 1. Vidéos réellement produites (statut READY)
    videos_count = db.query(VideoVersion).join(Project).filter(
        Project.user_id == user_id,
        VideoVersion.status == VideoStatus.READY
    ).count()

    # 2. Scripts générés (toutes versions confondues)
    scripts_count = db.query(ScriptVersion).join(Project).filter(
        Project.user_id == user_id
    ).count()

    # 3. Publications par statut (Publication -> VideoVersion -> Project)
    publications_query = (
        db.query(Publication.status, func.count(Publication.id))
        .join(VideoVersion, Publication.video_version_id == VideoVersion.id)
        .join(Project, VideoVersion.project_id == Project.id)
        .filter(Project.user_id == user_id)
        .group_by(Publication.status)
    )
    status_counts = {
        status: count for status, count in publications_query.all()
    }

    publications_published = status_counts.get(PublishStatus.PUBLISHED, 0)
    publications_failed = status_counts.get(PublishStatus.FAILED, 0)
    publications_scheduled = status_counts.get(PublishStatus.SCHEDULED, 0)

    # Taux de réussite : on ne considère que les publications terminées
    # (PUBLISHED + FAILED) afin de ne pas pénaliser les planifications en attente.
    finished = publications_published + publications_failed
    success_rate = round((publications_published / finished) * 100, 1) if finished else 0.0

    # 4. Durée cible moyenne des vidéos demandées (à ne pas confondre avec un
    #    temps de génération : il s'agit du paramètre `duration_target_sec`).
    avg_duration = db.query(func.avg(GenerationParams.duration_target_sec)).join(Project).filter(
        Project.user_id == user_id
    ).scalar() or 0

    minutes = int(avg_duration // 60)
    seconds = int(avg_duration % 60)
    avg_duration_str = f"{minutes}m {seconds:02d}s"

    # 5. Stockage réellement occupé (somme des poids de fichiers, en octets)
    total_size = db.query(func.sum(VideoVersion.file_size)).join(Project).filter(
        Project.user_id == user_id
    ).scalar() or 0

    return DashboardStats(
        videosGenerated=videos_count,
        scriptsGenerated=scripts_count,
        publicationsPublished=publications_published,
        publicationsFailed=publications_failed,
        publicationsScheduled=publications_scheduled,
        successRate=success_rate,
        avgTargetDuration=avg_duration_str,
        storageUsed=float(total_size),
    )
