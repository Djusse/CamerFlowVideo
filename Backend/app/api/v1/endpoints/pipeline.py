"""
Endpoints du Pipeline V2.

Ce module expose les trois endpoints du Pipeline V2 :
  - POST  /pipeline/run              : Lancer un batch de publications depuis un fichier Excel.
  - GET   /pipeline/status/{batch_id}: Consulter le statut courant de chaque ligne du batch.
  - GET   /pipeline/logs/{batch_id}  : Récupérer les logs structurés de chaque ligne du batch.

Requirements : 1.9, 9.1, 15.1, 15.4
"""

import logging
from typing import Any, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.pipeline import PipelineBatch, PipelineRow
from app.models.user import User
from app.services.pipeline_orchestrator import PipelineOrchestrator

logger = logging.getLogger(__name__)

router = APIRouter()

# ---------------------------------------------------------------------------
# Schémas de réponse Pydantic
# ---------------------------------------------------------------------------

class RunBatchResponse(BaseModel):
    """Réponse retournée après le démarrage d'un batch."""
    batch_id: str


class RowStatusItem(BaseModel):
    """Statut courant d'une ligne de pipeline."""
    row_id: str
    id_video: Optional[str]
    plateforme_cible: str
    type_publication: str
    status: str
    current_step: Optional[str]
    error_message: Optional[str]
    date_publication: Optional[str] = None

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

    orchestrator = PipelineOrchestrator()

    try:
        batch_id = await orchestrator.run_batch(
            file_bytes=file_bytes,
            filename=filename,
            user_id=str(current_user.id),
            db=db,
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

    rows: List[PipelineRow] = (
        db.query(PipelineRow)
        .filter(PipelineRow.batch_id == batch_id)
        .order_by(PipelineRow.row_number)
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
            date_publication=(
                row.date_publication.isoformat() if row.date_publication else None
            ),
        )
        for row in rows
    ]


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

    try:
        url = get_presigned_url(MINIO_BUCKET, object_key, expires_seconds=3600)
        if not url:
            raise HTTPException(status_code=404, detail="URL de streaming non disponible.")
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("get_video_stream_url : erreur MinIO — %s", exc)
        raise HTTPException(status_code=404, detail="Vidéo non disponible.")

    expires_at = (datetime.utcnow() + timedelta(hours=1)).isoformat() + "Z"
    return {"url": url, "expires_at": expires_at}
