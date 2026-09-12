"""
Endpoints API pour la surveillance du système (Monitoring).
Permet de consulter l'état des services tiers, l'historique des opérations (logs) 
et les indicateurs clés de performance (KPI) du tableau de bord.
"""
from fastapi import APIRouter, Query, Depends, Request
from fastapi.responses import StreamingResponse
from datetime import datetime
from typing import List, Optional
from sqlalchemy.orm import joinedload, Session
from sqlalchemy import func
import asyncio
import json
import logging

from app.schemas.monitor import (
    ServiceStatus,
    LogEntry,
    LogsResponse,
    DashboardStats,
    VideoMonitorItem,
)
from app.services.monitor_service import monitor
from app.core.db import get_db
from app.api.deps import get_current_active_user, get_current_user_from_query
from app.models.user import User
from app.models.video_version import VideoVersion
from app.models.project import Project
from app.models.generation_params import GenerationParams
from app.models.pipeline import PipelineRow, PipelineStatus
from app.models.publication import Publication
from app.models.script_version import ScriptVersion
from app.models.enums import PublishStatus, VideoStatus

logger = logging.getLogger(__name__)
router = APIRouter()


def _project_video_context(
    project: Optional[Project],
    params: Optional[GenerationParams],
    fallback_name: str = "Vidéo Pipeline",
) -> tuple[Optional[str], str, str, int, str]:
    """Construit les informations communes affichées par le moniteur."""
    if project is None:
        return None, fallback_name, "Projet vidéo", 0, ""

    project_type = "Projet vidéo"
    if params and params.objective:
        project_type = params.objective
    elif project.platforms:
        platforms = project.platforms if isinstance(project.platforms, list) else [project.platforms]
        project_type = ", ".join(str(platform).capitalize() for platform in platforms)

    duration = int(params.duration_target_sec or 0) if params else 0
    output_format = ""
    if params:
        output_format = (
            params.format.value
            if hasattr(params.format, "value")
            else str(params.format or "")
        )
    return project.id, project.name, project_type, duration, output_format


def _publication_fields(publications) -> tuple[str, Optional[str]]:
    """Retourne l'état social le plus significatif et son URL éventuelle."""
    if not publications:
        return "NOT_PUBLISHED", None

    statuses = {
        publication.status.value if hasattr(publication.status, "value") else str(publication.status)
        for publication in publications
    }
    if "PUBLISHED" in statuses:
        status = "PUBLISHED"
    elif "SCHEDULED" in statuses:
        status = "SCHEDULED"
    elif "FAILED" in statuses:
        status = "FAILED"
    else:
        status = "NOT_PUBLISHED"

    published_url = next(
        (publication.external_id for publication in publications if publication.external_id),
        None,
    )
    return status, published_url


def _video_monitor_item(
    video: VideoVersion,
    project: Project,
    params: Optional[GenerationParams],
) -> VideoMonitorItem:
    project_id, project_name, project_type, duration, output_format = _project_video_context(
        project, params
    )
    created_at = video.created_at
    publication_status, published_url = _publication_fields(video.publications)
    return VideoMonitorItem(
        id=video.id,
        source="video_version",
        source_id=str(video.id),
        project_id=project_id,
        project_name=project_name,
        project_type=project_type,
        version=video.version,
        status=video.status.value if hasattr(video.status, "value") else str(video.status),
        content_type="video",
        publication_type="video",
        publication_status=publication_status,
        published_url=published_url,
        video_url=video.video_url,
        job_id=video.job_id,
        provider=video.provider,
        duration=duration,
        format=output_format,
        created_at=created_at,
        updated_at=created_at,
    )


_PIPELINE_PROCESSING_STATUSES = {
    PipelineStatus.TTS,
    PipelineStatus.SRT,
    PipelineStatus.COMPOSING,
    PipelineStatus.PUBLISHING,
}


def _pipeline_monitor_status(status: PipelineStatus) -> str:
    """Convertit les étapes détaillées du Pipeline V2 en états UI communs."""
    if status in {PipelineStatus.PENDING, PipelineStatus.SCHEDULED}:
        return "PENDING"
    if status in {PipelineStatus.ROUTING, PipelineStatus.GENERATING}:
        return "GENERATING"
    if status in _PIPELINE_PROCESSING_STATUSES:
        return "PROCESSING"
    if status == PipelineStatus.PUBLISHED:
        return "READY"
    return "FAILED"


def _pipeline_monitor_item(
    row: PipelineRow,
    project: Optional[Project],
    params: Optional[GenerationParams],
) -> VideoMonitorItem:
    is_message = row.type_publication == "message_linkedin"
    fallback_name = row.id_video or f"Publication Pipeline {row.row_number}"
    project_id, project_name, project_type, duration, output_format = _project_video_context(
        project, params, fallback_name=fallback_name
    )
    created_at = row.created_at or row.updated_at or datetime.utcnow()
    updated_at = row.updated_at or created_at
    pipeline_status = row.status.value if hasattr(row.status, "value") else str(row.status)
    publication_status = (
        "PUBLISHED" if pipeline_status == "PUBLISHED"
        else "FAILED" if pipeline_status == "FAILED"
        else "SCHEDULED" if pipeline_status == "SCHEDULED"
        else "NOT_PUBLISHED"
    )
    return VideoMonitorItem(
        id=row.id,
        source="pipeline_row",
        source_id=row.id,
        project_id=project_id,
        project_name=project_name,
        project_type=project_type,
        version=1,
        status=_pipeline_monitor_status(row.status),
        content_type="message_linkedin" if is_message else "video",
        publication_type=row.type_publication,
        platform=row.plateforme_cible,
        message_text=row.script if is_message else None,
        publication_status=publication_status,
        published_url=row.published_url,
        video_url=row.video_url,
        job_id=row.id,
        provider="Pipeline V2",
        duration=duration,
        format=output_format or row.plateforme_cible,
        quality=pipeline_status,
        created_at=created_at,
        updated_at=updated_at,
    )


def _video_snapshot(db: Session, user_id: str) -> list[dict]:
    """Retourne les versions legacy et les lignes vidéo du Pipeline V2."""
    legacy_items = [
        _video_monitor_item(video, project, params)
        for video, project, params in (
            db.query(VideoVersion, Project, GenerationParams)
            .join(Project, VideoVersion.project_id == Project.id)
            .outerjoin(GenerationParams, Project.id == GenerationParams.project_id)
            .filter(Project.user_id == user_id)
            .all()
        )
    ]

    pipeline_items = [
        _pipeline_monitor_item(row, project, params)
        for row, project, params in (
            db.query(PipelineRow, Project, GenerationParams)
            .outerjoin(Project, PipelineRow.project_id == Project.id)
            .outerjoin(GenerationParams, Project.id == GenerationParams.project_id)
            .filter(PipelineRow.user_id == user_id)
            .all()
        )
    ]

    # Une future liaison VideoVersion/PipelineRow pourra utiliser job_id ou
    # video_url. On évite déjà de présenter deux fois un artefact identique,
    # y compris lorsque les deux lignes possèdent des identifiants techniques
    # différents mais pointent vers le même fichier.
    legacy_job_ids = {item.job_id for item in legacy_items if item.job_id}
    legacy_video_urls = {item.video_url for item in legacy_items if item.video_url}
    pipeline_items = [
        item for item in pipeline_items
        if item.job_id not in legacy_job_ids
        and item.video_url not in legacy_video_urls
    ]

    items = legacy_items + pipeline_items
    items.sort(key=lambda item: item.updated_at, reverse=True)
    return [item.model_dump(mode="json") for item in items]


@router.get("/videos", response_model=List[VideoMonitorItem])
async def get_video_monitor(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Retourne toutes les vidéos legacy et Pipeline V2 de l'utilisateur."""
    snapshot = _video_snapshot(db, current_user.id)
    return snapshot[skip:skip + limit]


def _load_video_snapshot(user_id: str) -> list[dict]:
    """Charge un snapshot avec une session courte dans un thread worker."""
    from app.core.db import SessionLocal

    db = SessionLocal()
    try:
        return _video_snapshot(db, user_id)
    finally:
        db.close()


@router.get("/videos/stream")
async def stream_video_monitor(
    request: Request,
    current_user: User = Depends(get_current_user_from_query),
):
    """Diffuse le snapshot global et les changements de vidéos via SSE."""
    user_id = current_user.id

    async def event_generator():
        last_snapshot = None
        while True:
            if await request.is_disconnected():
                break

            # Chaque itération ouvre une session courte : la connexion SSE ne
            # conserve jamais une transaction SQLAlchemy ouverte.
            snapshot = await asyncio.to_thread(_load_video_snapshot, user_id)

            if snapshot != last_snapshot:
                yield f"event: videos_update\ndata: {json.dumps(snapshot, ensure_ascii=False)}\n\n"
                last_snapshot = snapshot
            else:
                yield ": heartbeat\n\n"

            await asyncio.sleep(1)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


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
