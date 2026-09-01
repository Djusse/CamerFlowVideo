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

logger = logging.getLogger(__name__)
router = APIRouter()

@router.get("/status", response_model=List[ServiceStatus])
async def get_services_status(db: Session = Depends(get_db)):
    """
    Interroge en temps réel tous les composants externes (MinIO, OpenAI, JSON2Video).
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
    Fournit le volume de vidéos, le temps moyen et l'occupation du stockage.
    """
    # 1. Total des vidéos produites (Valides)
    videos_count = db.query(VideoVersion).join(Project).filter(
        Project.user_id == current_user.id,
        VideoVersion.status == "READY"
    ).count()

    # 2. Temps moyen estimé (basé sur la durée cible demandée)
    avg_duration = db.query(func.avg(GenerationParams.duration_target_sec)).join(Project).filter(
        Project.user_id == current_user.id
    ).scalar() or 0
    
    minutes = int(avg_duration // 60)
    seconds = int(avg_duration % 60)
    avg_time_str = f"{minutes}m {seconds:02d}s"

    # 3. Baromètre d'utilisation du stockage
    # On additionne le poids de tous les fichiers mp4 générés 
    total_size = db.query(func.sum(VideoVersion.file_size)).join(Project).filter(
        Project.user_id == current_user.id
    ).scalar() or 0
    
    # Seuil arbitraire de quota (1 Go pour cet utilisateur)
    quota = 1024 * 1024 * 1024
    storage_percent = min(round((total_size / quota) * 100, 1), 100.0)

    return DashboardStats(
        videosGenerated=videos_count,
        avgGenTime=avg_time_str,
        storageUsed=storage_percent
    )
