"""
Endpoints du Pipeline V2.

Ce module expose les endpoints du Pipeline V2 :
  - POST  /pipeline/run                    : Lancer un batch de publications depuis un fichier Excel.
  - GET   /pipeline/status/{batch_id}      : Consulter le statut courant de chaque ligne du batch.
  - GET   /pipeline/logs/{batch_id}       : Récupérer les logs structurés de chaque ligne du batch.
  - GET   /pipeline/status/{batch_id}/stream : Stream SSE des mises à jour de statut en temps réel.

Requirements : 1.9, 9.1, 15.1, 15.4
"""

import asyncio
import json
import logging
from typing import Any, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_current_user_from_query, get_db
from app.models.pipeline import PipelineBatch, PipelineRow, PipelineStatus
from app.models.user import User
from app.models.video_settings import VideoSettings
from app.services.pipeline_orchestrator import PipelineOrchestrator
from app.services.excel_importer import ExcelImporter, excel_row_to_preview

logger = logging.getLogger(__name__)

router = APIRouter()

# ---------------------------------------------------------------------------
# Schémas de réponse Pydantic
# ---------------------------------------------------------------------------

class RunBatchResponse(BaseModel):
    """Réponse retournée après le démarrage d'un batch."""
    batch_id: str


class ReviewContentUpdate(BaseModel):
    content: str


class ComplianceResponse(BaseModel):
    valid: bool
    total_rows: int
    valid_rows: int
    rows: list[dict]
    skipped_rows: list[dict]
    errors: list[str]
    warnings: list[str]


class RowStatusItem(BaseModel):
    """Statut courant d'une ligne de pipeline."""
    row_id: str
    id_video: Optional[str]
    plateforme_cible: str
    type_publication: str
    status: str
    current_step: Optional[str]
    error_message: Optional[str]
    video_url: Optional[str] = None  # URL de la vidéo stockée localement
    published_url: Optional[str] = None  # URL externe sur la plateforme sociale
    date_publication: Optional[str] = None
    message_linkedin: Optional[str] = None  # Contenu du message LinkedIn publié
    caption: Optional[str] = None  # Légende générée (réutilisable pour publier)
    hashtags: Optional[str] = None  # Hashtags validés extraits de la légende

    class Config:
        from_attributes = True


class RowLogItem(BaseModel):
    """Logs structurés d'une ligne de pipeline."""
    id_video: Optional[str]
    row_number: int
    log_data: Optional[Any]  # JSON brut tel que stocké en BDD

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# POST /pipeline/run
# ---------------------------------------------------------------------------

@router.post(
    "/run",
    response_model=RunBatchResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Lancer un batch de publications depuis un fichier Excel",
)
async def run_pipeline(
    file: UploadFile = File(...),
    script_version_id: str | None = Form(None),
    force: bool = Form(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Importe un fichier Excel et démarre le traitement asynchrone du batch.

    - Valide que le fichier est au format `.xlsx` ou `.xls`.
    - Délègue le parsing et l'orchestration à `PipelineOrchestrator.run_batch`.
    - Retourne le `batch_id` immédiatement (traitement en arrière-plan).

    Codes retour :
    - **202** : Batch démarré avec succès.
    - **400** : Extension de fichier non supportée.
    - **422** : Aucune ligne valide trouvée dans le fichier Excel.
    """
    # Validation de l'extension du fichier (Requirement 1.9)
    filename = file.filename or ""
    if not (filename.endswith(".xlsx") or filename.endswith(".xls")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Format de fichier non supporté. Seuls les fichiers .xlsx et .xls sont acceptés.",
        )

    file_bytes = await file.read()

    video_settings = db.query(VideoSettings).filter(
        VideoSettings.user_id == current_user.id
    ).first()
    publication_mode = (video_settings.publication_mode if video_settings else "SIMULATION") or "SIMULATION"
    real_confirmed = publication_mode == "REAL_ALLOWED"

    orchestrator = PipelineOrchestrator()

    try:
        batch_id = await orchestrator.run_batch(
            file_bytes=file_bytes,
            filename=filename,
            user_id=str(current_user.id),
            db=db,
            script_version_id=script_version_id,
            force=force,
            publication_mode=publication_mode,
            real_publication_confirmed=real_confirmed,
            source="excel_direct",
        )
    except ValueError as exc:
        # L'orchestrateur lève ValueError quand aucune ligne valide n'est trouvée
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    logger.info(
        "run_pipeline : batch démarré — batch_id=%s user_id=%s filename=%r",
        batch_id,
        current_user.id,
        filename,
    )

    return RunBatchResponse(batch_id=batch_id)


@router.post("/prepare", response_model=RunBatchResponse, status_code=status.HTTP_202_ACCEPTED)
async def prepare_pipeline(
    file: UploadFile = File(...),
    script_version_id: str | None = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Crée un batch et génère uniquement les scripts/messages pour revue."""
    filename = file.filename or ""
    if not filename.lower().endswith((".xlsx", ".xls")):
        raise HTTPException(status_code=400, detail="Format de fichier non supporté.")
    try:
        batch_id = await PipelineOrchestrator().prepare_batch(
            await file.read(), filename, str(current_user.id), db, script_version_id
        )
        return RunBatchResponse(batch_id=batch_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/review/{batch_id}/preparation-status")
def get_pipeline_preparation_status(batch_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Retourne la progression de génération des contenus de revue."""
    batch = db.query(PipelineBatch).filter(
        PipelineBatch.id == batch_id,
        PipelineBatch.user_id == str(current_user.id),
    ).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch introuvable")

    rows = db.query(PipelineRow).filter(PipelineRow.batch_id == batch_id).all()
    generated = sum(
        row.status in (PipelineStatus.REVIEW_PENDING, PipelineStatus.REVIEWED)
        and bool((row.script or "").strip())
        for row in rows
    )
    failed = sum(row.status == PipelineStatus.FAILED for row in rows)
    return {
        "batch_id": batch.id,
        "status": batch.status,
        "generated": generated,
        "failed": failed,
        "total": len(rows),
        "completed": generated + failed >= len(rows),
    }


@router.post("/review/{batch_id}/cancel")
def cancel_pipeline_preparation(batch_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Annule une préparation de revue sans lancer de production."""
    batch = db.query(PipelineBatch).filter(
        PipelineBatch.id == batch_id,
        PipelineBatch.user_id == str(current_user.id),
    ).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch introuvable")
    if batch.status == "READY":
        raise HTTPException(status_code=409, detail="Ce batch est déjà confirmé")
    batch.status = "CANCELLED"
    db.commit()
    return {"batch_id": batch.id, "status": batch.status}


@router.get("/review/{batch_id}")
def get_pipeline_review(batch_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    batch = db.query(PipelineBatch).filter(PipelineBatch.id == batch_id, PipelineBatch.user_id == str(current_user.id)).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch introuvable")
    rows = db.query(PipelineRow).filter(PipelineRow.batch_id == batch_id).order_by(PipelineRow.row_number).all()
    return {
        "batch_id": batch.id, "status": batch.status, "total": len(rows),
        "validated": sum(row.status == PipelineStatus.REVIEWED for row in rows),
        "rows": [{"row_id": row.id, "row_number": row.row_number, "id_video": row.id_video,
                   "type_publication": row.type_publication, "plateforme_cible": row.plateforme_cible,
                   "status": row.status.value, "content": row.script, "caption": row.caption,
                   "date_publication": row.date_publication.isoformat() if row.date_publication else None,
                   "error_message": row.error_message} for row in rows],
    }


@router.patch("/review/{row_id}")
async def update_pipeline_review(row_id: str, payload: ReviewContentUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    try:
        row = await PipelineOrchestrator().update_review_content(
            row_id,
            str(current_user.id),
            payload.content,
            db,
        )
        return {"row_id": row.id, "status": row.status.value, "content": row.script}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/review/{row_id}/validate")
def validate_pipeline_review(row_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    try:
        row = PipelineOrchestrator().validate_review_row(row_id, str(current_user.id), db)
        return {"row_id": row.id, "status": row.status.value, "content": row.script}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/review/{batch_id}/confirm", status_code=status.HTTP_202_ACCEPTED)
async def confirm_pipeline_review(batch_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    try:
        await PipelineOrchestrator().confirm_batch(batch_id, str(current_user.id), db)
        return {"batch_id": batch_id, "status": "READY"}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/validate", response_model=ComplianceResponse)
async def validate_pipeline_file(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    """Valide un Excel sans lancer le pipeline ni appeler de provider IA."""
    filename = file.filename or ""
    if not filename.lower().endswith((".xlsx", ".xls")):
        raise HTTPException(status_code=400, detail="Format de fichier non supporté. Seuls les fichiers .xlsx et .xls sont acceptés.")
    result = ExcelImporter().parse(await file.read(), filename)
    warnings = [warning for row in result.valid_rows for warning in row.warnings]
    return ComplianceResponse(
        valid=not result.errors and bool(result.valid_rows),
        total_rows=len(result.valid_rows) + len(result.skipped_rows),
        valid_rows=len(result.valid_rows),
        rows=[excel_row_to_preview(row) for row in result.valid_rows],
        skipped_rows=result.skipped_rows,
        errors=result.errors,
        warnings=warnings,
    )


# ---------------------------------------------------------------------------
# GET /pipeline/status/{batch_id}
# ---------------------------------------------------------------------------

@router.get(
    "/status/{batch_id}",
    response_model=List[RowStatusItem],
    summary="Consulter le statut courant de chaque ligne du batch",
)
def get_pipeline_status(
    batch_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Retourne le statut courant de toutes les lignes appartenant au batch.

    Chaque entrée indique :
    - `row_id`            : UUID de la PipelineRow (pour le lecteur vidéo).
    - `id_video`          : Identifiant métier de la ligne Excel.
    - `plateforme_cible`  : Plateforme de destination.
    - `type_publication`  : `video` ou `message_linkedin`.
    - `status`            : Statut courant (`PENDING`, `ROUTING`, `GENERATING`, …, `FAILED`).
    - `current_step`      : Étape en cours d'exécution.
    - `error_message`     : Message d'erreur si la ligne est en échec.

    Codes retour :
    - **200** : Liste des statuts.
    - **404** : `batch_id` inconnu.

    Requirement 15.1
    """
    batch = db.query(PipelineBatch).filter(PipelineBatch.id == batch_id).first()
    if batch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Batch '{batch_id}' introuvable.",
        )

    # Force le rechargement des données depuis la base de données
    # pour voir les changements commités par le pipeline asynchrone
    db.expire_all()

    rows: List[PipelineRow] = (
        db.query(PipelineRow)
        .filter(PipelineRow.batch_id == batch_id)
        .order_by(PipelineRow.row_number)
        .all()
    )

    from app.services.publication_draft import split_caption

    items: List[RowStatusItem] = []
    for row in rows:
        raw_caption = row.caption or ""
        _, hashtags = split_caption(raw_caption)
        items.append(
            RowStatusItem(
                row_id=row.id,
                id_video=row.id_video,
                plateforme_cible=row.plateforme_cible,
                type_publication=row.type_publication,
                status=row.status.value if hasattr(row.status, "value") else str(row.status),
                current_step=row.current_step,
                error_message=row.error_message,
                video_url=row.video_url,
                published_url=row.published_url,
                date_publication=(
                    row.date_publication.isoformat() if row.date_publication else None
                ),
                message_linkedin=(
                    row.script if row.type_publication == "message_linkedin" else None
                ),
                caption=raw_caption or None,
                hashtags=hashtags or None,
            )
        )

    return items


# ---------------------------------------------------------------------------
# GET /pipeline/logs/{batch_id}
# ---------------------------------------------------------------------------

@router.get(
    "/logs/{batch_id}",
    response_model=List[RowLogItem],
    summary="Récupérer les logs structurés de chaque ligne du batch",
)
def get_pipeline_logs(
    batch_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Retourne les logs structurés (JSON) de toutes les lignes du batch.

    Chaque entrée expose le champ `log_data` tel qu'il est stocké en base de
    données, ce qui permet au frontend de reconstituer la progression étape
    par étape.

    Codes retour :
    - **200** : Liste des logs.
    - **404** : `batch_id` inconnu.

    Requirement 15.4
    """
    batch = db.query(PipelineBatch).filter(PipelineBatch.id == batch_id).first()
    if batch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Batch '{batch_id}' introuvable.",
        )

    # Force le rechargement des données depuis la base de données
    # pour voir les changements commités par le pipeline asynchrone
    db.expire_all()

    rows: List[PipelineRow] = (
        db.query(PipelineRow)
        .filter(PipelineRow.batch_id == batch_id)
        .order_by(PipelineRow.row_number)
        .all()
    )

    return [
        RowLogItem(
            id_video=row.id_video,
            row_number=row.row_number,
            log_data=row.log_data,
        )
        for row in rows
    ]


# ---------------------------------------------------------------------------
# GET /pipeline/status/{batch_id}/stream (SSE)
# ---------------------------------------------------------------------------

@router.get(
    "/status/{batch_id}/stream",
    summary="Stream SSE des mises à jour de statut en temps réel",
)
async def stream_pipeline_status(
    batch_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_query),
):
    """
    Stream Server-Sent Events (SSE) des mises à jour de statut en temps réel.

    Avantages par rapport au polling :
    - Mises à jour immédiates dès que le statut change
    - Charge réseau minimale (une seule connexion persistante)
    - Pas de problèmes de cache

    L'envoi se termine automatiquement quand le statut atteint PUBLISHED ou FAILED.

    Codes retour :
    - **200** : Stream SSE actif
    - **404** : batch_id inconnu
    """
    batch = db.query(PipelineBatch).filter(PipelineBatch.id == batch_id).first()
    if batch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Batch '{batch_id}' introuvable.",
        )

    async def event_generator():
        last_status = None
        while True:
            # Force le rechargement des données depuis la base de données
            db.expire_all()

            rows: List[PipelineRow] = (
                db.query(PipelineRow)
                .filter(PipelineRow.batch_id == batch_id)
                .order_by(PipelineRow.row_number)
                .all()
            )

            if not rows:
                logger.warning(f"SSE stream: Aucune ligne trouvée pour batch {batch_id}")
                break

            # Créer la réponse actuelle
            current_status_data = [
                RowStatusItem(
                    row_id=row.id,
                    id_video=row.id_video,
                    plateforme_cible=row.plateforme_cible,
                    type_publication=row.type_publication,
                    status=row.status.value if hasattr(row.status, "value") else str(row.status),
                    current_step=row.current_step,
                    error_message=row.error_message,
                    video_url=row.video_url,
                    published_url=row.published_url,
                    date_publication=(
                        row.date_publication.isoformat() if row.date_publication else None
                    ),
                )
                for row in rows
            ]

            # Envoyer seulement si le statut a changé
            if current_status_data != last_status:
                # Convertir les objets Pydantic en dict pour la sérialisation JSON
                serializable_data = [item.model_dump() for item in current_status_data]
                # Format SSE : event: nom\ndata: json\n\n
                yield f"event: status_update\ndata: {json.dumps(serializable_data)}\n\n"
                last_status = current_status_data

            # Vérifier si le pipeline est terminé
            is_complete = all(
                row.status in ["PUBLISHED", "FAILED"]
                for row in rows
            )

            if is_complete:
                logger.info(f"SSE stream: Pipeline terminé pour batch {batch_id}")
                yield f"event: complete\ndata: {json.dumps({'message': 'Pipeline terminé'})}\n\n"
                break

            # Attendre avant de vérifier à nouveau (1 seconde)
            await asyncio.sleep(1)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        },
    )


# ---------------------------------------------------------------------------
# GET /pipeline/video/{row_id}/stream-url
# ---------------------------------------------------------------------------

@router.get(
    "/video/{row_id}/stream-url",
    summary="Générer une URL présignée pour le streaming vidéo d'une PipelineRow",
)
def get_video_stream_url(
    row_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Génère une URL présignée MinIO valide 1h pour la vidéo d'une PipelineRow.

    - Vérifie que la PipelineRow appartient à l'utilisateur courant (JWT)
    - Vérifie que le statut est PUBLISHED
    - Génère une URL présignée pour la clé `pipeline/batches/{batch_id}/{row_id}/video.mp4`
    - Retourne { "url": "...", "expires_at": "..." }
    - Retourne 404 si la ligne est introuvable ou si la vidéo n'est pas disponible

    Requirement 16.5
    """
    from datetime import datetime, timedelta
    from app.core.minio_client import MINIO_BUCKET, get_presigned_url

    row = db.query(PipelineRow).filter(
        PipelineRow.id == row_id,
        PipelineRow.user_id == str(current_user.id),
    ).first()

    if row is None:
        raise HTTPException(status_code=404, detail="Ligne introuvable.")

    row_status = row.status.value if hasattr(row.status, "value") else str(row.status)
    if row_status != "PUBLISHED":
        raise HTTPException(
            status_code=404,
            detail="La vidéo n'est pas encore disponible (statut != PUBLISHED).",
        )

    object_key = f"pipeline/batches/{row.batch_id}/{row_id}/video.mp4"

    # Essayer d'abord MinIO (URL présignée) - seulement si le fichier existe
    try:
        from app.core.minio_client import minio_client
        if minio_client.bucket_exists(MINIO_BUCKET) and minio_client.stat_object(MINIO_BUCKET, object_key):
            url = get_presigned_url(MINIO_BUCKET, object_key, expires_seconds=3600)
            if url:
                expires_at = (datetime.utcnow() + timedelta(hours=1)).isoformat() + "Z"
                return {"url": url, "expires_at": expires_at}
    except Exception as exc:
        logger.warning("get_video_stream_url : fichier non trouvé dans MinIO — %s", exc)

    # Fallback : utiliser l'URL interne stockée dans la base de données
    # Cette URL pointe vers /files/download qui sert depuis MySQL
    if row.video_url:
        logger.info("get_video_stream_url : fallback sur URL interne MySQL — %s", row.video_url)
        # L'URL interne n'expire pas, mais on retourne une date fictive pour compatibilité
        expires_at = (datetime.utcnow() + timedelta(hours=24)).isoformat() + "Z"
        return {"url": row.video_url, "expires_at": expires_at}

    # Si aucune URL n'est disponible
    raise HTTPException(status_code=404, detail="Vidéo non disponible.")


# ---------------------------------------------------------------------------
# GET /pipeline/published
# ---------------------------------------------------------------------------

@router.get(
    "/published",
    response_model=List[RowStatusItem],
    summary="Récupérer toutes les lignes publiées de l'utilisateur courant",
)
def get_published_pipelines(
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Retourne toutes les lignes de pipeline publiées (status=PUBLISHED) 
    appartenant à l'utilisateur courant, triées par date de publication décroissante.
    
    Paramètres :
    - skip : Nombre de résultats à ignorer (pagination)
    - limit : Nombre maximum de résultats à retourner
    
    Chaque entrée contient :
    - row_id : UUID de la PipelineRow
    - id_video : Identifiant métier de la vidéo
    - plateforme_cible : Plateforme de destination
    - type_publication : Type de publication (video, message_linkedin)
    - status : Statut (toujours PUBLISHED ici)
    - current_step : Étape courante
    - error_message : Message d'erreur (null si publié)
    - video_url : URL de la vidéo stockée localement
    - published_url : URL externe sur la plateforme sociale
    - date_publication : Date de publication
    
    Codes retour :
    - 200 : Liste des pipelines publiés
    """
    from app.models.pipeline import PipelineStatus
    
    rows: List[PipelineRow] = (
        db.query(PipelineRow)
        .filter(
            PipelineRow.user_id == str(current_user.id),
            PipelineRow.status == PipelineStatus.PUBLISHED
        )
        .order_by(PipelineRow.date_publication.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    
    return [
        RowStatusItem(
            row_id=row.id,
            id_video=row.id_video,
            plateforme_cible=row.plateforme_cible,
            type_publication=row.type_publication,
            status=row.status.value if hasattr(row.status, "value") else str(row.status),
            current_step=row.current_step,
            error_message=row.error_message,
            video_url=row.video_url,
            published_url=row.published_url,
            date_publication=(
                row.date_publication.isoformat() if row.date_publication else None
            ),
            message_linkedin=(
                row.script if row.type_publication == "message_linkedin" else None
            ),
        )
        for row in rows
    ]
