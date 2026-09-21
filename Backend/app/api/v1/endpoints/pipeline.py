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
import os
from typing import Any, List, Optional
from urllib.parse import unquote, urlparse

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_current_user_from_query, get_db
from app.crud.stored_file import get_file
from app.models.pipeline import PipelineBatch, PipelineRow, PipelineStatus
from app.models.user import User
from app.models.video_settings import VideoSettings
from app.services.pipeline_orchestrator import PipelineOrchestrator
from app.services.excel_importer import ExcelImporter, excel_row_to_preview

logger = logging.getLogger(__name__)

router = APIRouter()


def _get_legacy_minio_object(video_url: Optional[str]):
    """Retourne un client et une clé pour une ancienne URL MinIO locale.

    Les anciennes lignes Pipeline ont été produites avec un MinIO local et
    contiennent encore une URL présignée vers ce stockage. Après le passage à
    R2, le client principal ne peut plus retrouver ces objets. Ce fallback ne
    s'active que pour une URL historique explicite et reste côté backend.
    """
    if not video_url:
        return None

    parsed = urlparse(video_url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None

    configured_endpoint = os.getenv("MINIO_LEGACY_ENDPOINT")
    parsed_hostname = (parsed.hostname or "").lower()
    local_hosts = {"localhost", "127.0.0.1", "::1", "minio"}
    if configured_endpoint:
        configured_url = urlparse(
            configured_endpoint if "://" in configured_endpoint
            else f"//{configured_endpoint}"
        )
        configured_host = configured_url.netloc.lower()
        if parsed.netloc.lower() != configured_host:
            return None
        legacy_endpoint = configured_host
    else:
        if parsed_hostname not in local_hosts:
            return None
        legacy_endpoint = parsed.netloc

    path_parts = [unquote(part) for part in parsed.path.split("/") if part]
    if len(path_parts) < 2:
        return None

    bucket_name = path_parts[0]
    object_name = "/".join(path_parts[1:])
    legacy_secure = os.getenv(
        "MINIO_LEGACY_SECURE",
        "true" if parsed.scheme.lower() == "https" else "false",
    ).lower() == "true"
    access_key = os.getenv("MINIO_LEGACY_ACCESS_KEY") or os.getenv("MINIO_ROOT_USER")
    secret_key = os.getenv("MINIO_LEGACY_SECRET_KEY") or os.getenv("MINIO_ROOT_PASSWORD")
    if not access_key or not secret_key:
        logger.warning(
            "Fallback MinIO legacy ignoré : identifiants MINIO_LEGACY_* absents."
        )
        return None

    try:
        from minio import Minio

        client = Minio(
            legacy_endpoint,
            access_key=access_key,
            secret_key=secret_key,
            secure=legacy_secure,
        )
        return client, bucket_name, object_name
    except Exception as exc:
        logger.warning("Création du client MinIO legacy impossible : %s", exc)
        return None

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
    """Logs structurés d'une ligne de pipeline.

    ``row_id`` est la seule clé d'appariement fiable : ``id_video`` est un
    libellé métier que plusieurs lignes du même fichier peuvent partager.
    """
    row_id: str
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
    generate_only: bool = Form(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Importe un fichier Excel et démarre le traitement asynchrone du batch.

    - Valide que le fichier est au format `.xlsx` ou `.xls`.
    - Délègue le parsing et l'orchestration à `PipelineOrchestrator.run_batch`.
    - Retourne le `batch_id` immédiatement (traitement en arrière-plan).

    ``generate_only=True`` force la simulation : la vidéo est générée et rendue
    disponible sans aucun appel de publication externe. C'est le mode utilisé par
    l'étape « Génération vidéo » du workflow manuel, où la publication effective
    relève de l'étape suivante (PublicationManager). Sans ce garde-fou, un
    réglage global ``REAL_ALLOWED`` dans Settings déclenchait une publication
    réelle dès l'écran de génération.

    Codes retour :
    - **202** : Batch démarré avec succès.
    - **400** : Extension de fichier non supportée.
    - **422** : Aucune ligne valide trouvée dans le fichier Excel.
    """
    # Validation de l'extension du fichier (Requirement 1.9)
    filename = file.filename or ""
    if not filename.lower().endswith(".xlsx"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Format de fichier non supporté. Seuls les fichiers .xlsx sont acceptés.",
        )

    file_bytes = await file.read()

    # Le mode est figé au lancement du batch pour rester stable pendant toute
    # l'exécution, même si l'utilisateur modifie ses réglages entre-temps.
    publication_mode = "SIMULATION"
    real_confirmed = False
    if not generate_only:
        video_settings = db.query(VideoSettings).filter(
            VideoSettings.user_id == current_user.id
        ).first()
        publication_mode = (
            video_settings.publication_mode if video_settings else "SIMULATION"
        ) or "SIMULATION"
        real_confirmed = publication_mode == "REAL_ALLOWED"
    else:
        logger.info(
            "run_pipeline : generate_only=True — batch limité à la génération "
            "vidéo (aucune publication externe) user_id=%s",
            current_user.id,
        )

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
    if not filename.lower().endswith(".xlsx"):
        raise HTTPException(status_code=400, detail="Format de fichier non supporté. Utilisez .xlsx.")
    video_settings = db.query(VideoSettings).filter(
        VideoSettings.user_id == current_user.id
    ).first()
    publication_mode = (
        video_settings.publication_mode if video_settings else "SIMULATION"
    ) or "SIMULATION"
    real_confirmed = publication_mode == "REAL_ALLOWED"
    try:
        batch_id = await PipelineOrchestrator().prepare_batch(
            await file.read(),
            filename,
            str(current_user.id),
            db,
            script_version_id,
            publication_mode=publication_mode,
            real_publication_confirmed=real_confirmed,
            source="excel_review",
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


@router.post("/review/{row_id}/regenerate")
async def regenerate_pipeline_review(row_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Relance la génération du contenu d'une ligne en revue (après un échec)."""
    try:
        row = await PipelineOrchestrator().regenerate_review_row(row_id, str(current_user.id), db)
        return {
            "row_id": row.id,
            "status": row.status.value,
            "content": row.script,
            "error_message": row.error_message,
        }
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
    batch = db.query(PipelineBatch).filter(
        PipelineBatch.id == batch_id,
        PipelineBatch.user_id == str(current_user.id),
    ).first()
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
    batch = db.query(PipelineBatch).filter(
        PipelineBatch.id == batch_id,
        PipelineBatch.user_id == str(current_user.id),
    ).first()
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
            row_id=row.id,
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
    batch = db.query(PipelineBatch).filter(
        PipelineBatch.id == batch_id,
        PipelineBatch.user_id == str(current_user.id),
    ).first()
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
                (row.status.value if hasattr(row.status, "value") else str(row.status))
                in {"PUBLISHED", "FAILED", "SCHEDULED", "READY"}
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
# GET /pipeline/video/{row_id}/stream
# ---------------------------------------------------------------------------

@router.get(
    "/video/{row_id}/stream",
    summary="Lire une vidéo Pipeline via un proxy backend authentifié",
)
def stream_pipeline_video(
    row_id: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_query),
):
    """Diffuse une vidéo sans exposer d'URL présignée expirante au navigateur.

    Le navigateur reçoit une URL stable CamerFlow et le backend renouvelle l'accès
    au stockage à chaque requête. Le support des requêtes Range est nécessaire au
    lecteur HTML5 et aux reprises de téléchargement.
    """
    row = db.query(PipelineRow).filter(
        PipelineRow.id == row_id,
        PipelineRow.user_id == str(current_user.id),
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Ligne introuvable.")

    row_status = row.status.value if hasattr(row.status, "value") else str(row.status)
    if row_status not in {"READY", "PUBLISHED"}:
        raise HTTPException(status_code=404, detail="La vidéo n'est pas encore disponible.")

    object_key = f"pipeline/batches/{row.batch_id}/{row_id}/video.mp4"
    range_header = request.headers.get("range")
    minio_object = None
    total_size: Optional[int] = None
    content_type = "video/mp4"

    try:
        from app.core.minio_client import MINIO_BUCKET, minio_client

        if minio_client.bucket_exists(MINIO_BUCKET):
            stat = minio_client.stat_object(MINIO_BUCKET, object_key)
            minio_object = (minio_client, MINIO_BUCKET, object_key)
            total_size = stat.size
            content_type = stat.content_type or content_type
    except Exception as exc:
        logger.info("stream_pipeline_video : lecture R2 indisponible — %s", exc)

    # Compatibilité avec les vidéos produites avant le passage de MinIO local à
    # R2. Le client legacy est créé uniquement si la référence historique
    # pointe vers un objet concret ; l'URL présignée n'est jamais transmise.
    if minio_object is None:
        legacy_object = _get_legacy_minio_object(row.video_url)
        if legacy_object:
            legacy_client, legacy_bucket, legacy_key = legacy_object
            try:
                if legacy_client.bucket_exists(legacy_bucket):
                    stat = legacy_client.stat_object(legacy_bucket, legacy_key)
                    minio_object = (legacy_client, legacy_bucket, legacy_key)
                    total_size = stat.size
                    content_type = stat.content_type or content_type
                    logger.info(
                        "stream_pipeline_video : vidéo legacy retrouvée — row_id=%s",
                        row_id,
                    )
            except Exception as exc:
                logger.info(
                    "stream_pipeline_video : lecture MinIO legacy indisponible — %s",
                    exc,
                )

    if minio_object and total_size is not None:
        start = 0
        end = total_size - 1
        status_code = 200

        if range_header:
            if not range_header.startswith("bytes=") or "," in range_header:
                raise HTTPException(status_code=416, detail="Plage vidéo non supportée.")
            raw_range = range_header[6:].strip()
            raw_start, raw_end = (raw_range.split("-", 1) + [""])[:2]
            try:
                if raw_start:
                    start = int(raw_start)
                    end = int(raw_end) if raw_end else end
                else:
                    suffix_length = int(raw_end)
                    start = max(total_size - suffix_length, 0)
                if start < 0 or start >= total_size or end < start:
                    raise ValueError
                end = min(end, total_size - 1)
            except (TypeError, ValueError):
                raise HTTPException(status_code=416, detail="Plage vidéo invalide.") from None
            status_code = 206

        length = end - start + 1
        source = None
        try:
            storage_client, bucket_name, key = minio_object
            source = storage_client.get_object(
                bucket_name,
                key,
                offset=start,
                length=length,
            )

            def iter_object():
                try:
                    while True:
                        try:
                            chunk = source.read(1024 * 1024)
                        except (TimeoutError, OSError) as exc:
                            # Une lecture R2 peut expirer après l'envoi des
                            # en-têtes HTTP. À ce stade, il n'est plus possible
                            # de modifier le code HTTP : on arrête proprement
                            # le flux plutôt que de produire une exception ASGI.
                            logger.warning(
                                "stream_pipeline_video : timeout pendant la lecture R2 — row_id=%s : %s",
                                row_id,
                                exc,
                            )
                            break
                        except Exception as exc:
                            # urllib3 remonte selon sa version une exception
                            # dédiée qui n'est pas toujours importable de la
                            # même manière. Le générateur reste résilient aux
                            # erreurs tardives de transport.
                            logger.warning(
                                "stream_pipeline_video : erreur de lecture R2 — row_id=%s : %s",
                                row_id,
                                exc,
                            )
                            break
                        if not chunk:
                            break
                        yield chunk
                finally:
                    try:
                        source.close()
                    except Exception as exc:
                        logger.debug(
                            "stream_pipeline_video : fermeture du flux impossible — row_id=%s : %s",
                            row_id,
                            exc,
                        )
                    try:
                        source.release_conn()
                    except Exception as exc:
                        logger.debug(
                            "stream_pipeline_video : libération de la connexion impossible — row_id=%s : %s",
                            row_id,
                            exc,
                        )

            headers = {
                "Accept-Ranges": "bytes",
                "Content-Length": str(length),
                "Cache-Control": "no-store",
            }
            if status_code == 206:
                headers["Content-Range"] = f"bytes {start}-{end}/{total_size}"
            return StreamingResponse(
                iter_object(),
                status_code=status_code,
                media_type=content_type,
                headers=headers,
            )
        except Exception as exc:
            if source is not None:
                try:
                    source.close()
                except Exception:
                    pass
                try:
                    source.release_conn()
                except Exception:
                    pass
            logger.warning("stream_pipeline_video : lecture MinIO impossible — %s", exc)

    stored = get_file(db, object_key)
    if not stored or not stored.data:
        raise HTTPException(status_code=404, detail="Vidéo non disponible.")

    data = bytes(stored.data)
    total_size = len(data)
    start = 0
    end = total_size - 1
    status_code = 200
    if range_header:
        if not range_header.startswith("bytes=") or "," in range_header:
            raise HTTPException(status_code=416, detail="Plage vidéo non supportée.")
        raw_start, raw_end = (range_header[6:].strip().split("-", 1) + [""])[:2]
        try:
            if raw_start:
                start = int(raw_start)
                end = int(raw_end) if raw_end else end
            else:
                start = max(total_size - int(raw_end), 0)
            if start < 0 or start >= total_size or end < start:
                raise ValueError
            end = min(end, total_size - 1)
            status_code = 206
        except (TypeError, ValueError):
            raise HTTPException(status_code=416, detail="Plage vidéo invalide.") from None

    headers = {
        "Accept-Ranges": "bytes",
        "Content-Length": str(end - start + 1),
        "Cache-Control": "no-store",
    }
    if status_code == 206:
        headers["Content-Range"] = f"bytes {start}-{end}/{total_size}"
    return Response(
        content=data[start:end + 1],
        status_code=status_code,
        media_type=stored.content_type or "video/mp4",
        headers=headers,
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
