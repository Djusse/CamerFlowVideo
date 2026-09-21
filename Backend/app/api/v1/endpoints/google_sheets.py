"""
Endpoints API pour l'intégration Google Sheets (Pipeline V2 / Document 0).
"""

from fastapi import APIRouter, HTTPException, Depends
from typing import Dict, Any, Optional, List, Literal
from pydantic import BaseModel
import logging
from sqlalchemy.orm import Session

from app.services.google_sheets_service import google_sheets_service, GoogleSheetsParseResult
from app.services.excel_importer import excel_row_to_preview, rows_to_xlsx_bytes
from app.services.pipeline_orchestrator import PipelineOrchestrator
from app.services.oauth_service import OAuthService
from app.api.deps import get_current_user, get_oauth_service, get_db
from app.models.user import User
from app.models.auto_publish_config import AutoPublishConfig
from app.models.video_settings import VideoSettings

logger = logging.getLogger(__name__)

router = APIRouter()


class SpreadsheetRequest(BaseModel):
    range_name: Optional[str] = "A:AF"
    selected_rows: Optional[List[int]] = None


class BatchProcessResponse(BaseModel):
    success: bool = True
    batch_id: Optional[str] = None
    total: int
    errors: List[str]


class SpreadsheetResponse(BaseModel):
    success: bool
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


def _compliance_data(result: GoogleSheetsParseResult) -> dict:
    warnings = list(result.warnings)
    warnings.extend(warning for row in result.excel_rows for warning in row.warnings)
    return {
        "valid": not result.errors and bool(result.excel_rows),
        "total_rows": result.total_rows,
        "valid_rows": result.valid_rows,
        "rows": [excel_row_to_preview(row) for row in result.excel_rows],
        "skipped_rows": result.skipped_rows,
        "errors": result.errors,
        "warnings": warnings,
    }


class AutoPublishConfigRequest(BaseModel):
    range_name: str = "A:AF"
    is_active: bool = True
    publication_mode: Literal["SIMULATION", "REAL_ALLOWED"] = "SIMULATION"
    real_publication_confirmed: bool = False


class AutoPublishConfigResponse(BaseModel):
    id: str
    spreadsheet_id: str
    range_name: str
    last_processed_row: int
    is_active: bool
    publication_mode: Literal["SIMULATION", "REAL_ALLOWED"]
    real_publication_confirmed: bool


class GoogleAuthResponse(BaseModel):
    auth_url: str
    state: str
    code_verifier: Optional[str] = None
    provider: str


class GoogleCallbackRequest(BaseModel):
    code: str
    state: str
    code_verifier: Optional[str] = None


@router.get("/auth/url", response_model=GoogleAuthResponse)
async def get_google_auth_url(
    oauth_service: OAuthService = Depends(get_oauth_service),
):
    """Génère l'URL d'authentification Google."""
    scopes = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
    auth_info = oauth_service.get_google_auth_url(scopes=scopes)
    return GoogleAuthResponse(**auth_info)


@router.post("/auth/callback")
async def google_auth_callback(
    request: GoogleCallbackRequest,
    current_user: User = Depends(get_current_user),
    oauth_service: OAuthService = Depends(get_oauth_service),
):
    """Gère le callback d'authentification Google."""
    logger.info("Callback Google reçu pour user %s", current_user.id)
    token_data = await oauth_service.exchange_google_code_for_token(
        code=request.code,
        state=request.state,
        code_verifier=request.code_verifier,
    )
    if not token_data:
        raise HTTPException(status_code=400, detail="Échec de l'échange du code Google")

    success = await oauth_service.save_google_connection(current_user.id, token_data)
    if not success:
        raise HTTPException(status_code=500, detail="Erreur lors de la sauvegarde de la connexion Google")

    return {"success": True, "message": "Connexion Google réussie"}


@router.get("/connections")
async def get_google_connections(
    current_user: User = Depends(get_current_user),
    oauth_service: OAuthService = Depends(get_oauth_service),
):
    """Récupère les connexions Google de l'utilisateur."""
    connections = oauth_service.get_user_connections(current_user.id, "google")
    return {
        "success": True,
        "connections": [
            {
                "id": c.id,
                "platform": c.provider_name,
                "created_at": c.created_at.isoformat() if c.created_at else None,
                "expires_at": c.token_expires_at.isoformat() if c.token_expires_at else None,
                "is_active": c.connection_status == "CONNECTED",
            }
            for c in connections
        ],
    }


@router.delete("/connections/{connection_id}")
async def delete_google_connection(
    connection_id: str,
    current_user: User = Depends(get_current_user),
    oauth_service: OAuthService = Depends(get_oauth_service),
):
    """Supprime une connexion Google."""
    success = oauth_service.delete_connection(connection_id, current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Connexion non trouvée")
    return {"success": True, "message": "Connexion supprimée"}


@router.get("/spreadsheet/{spreadsheet_id}/auto-publish", response_model=Optional[AutoPublishConfigResponse])
async def get_auto_publish_config(
    spreadsheet_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Récupère la configuration d'auto-publication pour cette feuille."""
    config = db.query(AutoPublishConfig).filter(
        AutoPublishConfig.user_id == current_user.id,
        AutoPublishConfig.spreadsheet_id == spreadsheet_id,
    ).first()
    if not config:
        return None
    return AutoPublishConfigResponse(
        id=config.id,
        spreadsheet_id=config.spreadsheet_id,
        range_name=config.range_name,
        last_processed_row=config.last_processed_row,
        is_active=config.is_active,
        publication_mode=config.publication_mode or "SIMULATION",
        real_publication_confirmed=bool(config.real_publication_confirmed),
    )


@router.post("/spreadsheet/{spreadsheet_id}/auto-publish", response_model=AutoPublishConfigResponse)
async def set_auto_publish_config(
    spreadsheet_id: str,
    request: AutoPublishConfigRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Active ou met à jour la configuration d'auto-publication."""
    config = db.query(AutoPublishConfig).filter(
        AutoPublishConfig.user_id == current_user.id,
        AutoPublishConfig.spreadsheet_id == spreadsheet_id,
    ).first()
    if request.publication_mode == "REAL_ALLOWED" and not request.real_publication_confirmed:
        raise HTTPException(
            status_code=400,
            detail="Confirmation explicite obligatoire pour activer les publications réelles automatiques",
        )

    if config:
        config.range_name = request.range_name
        config.is_active = request.is_active
        config.publication_mode = request.publication_mode
        config.real_publication_confirmed = request.real_publication_confirmed
    else:
        config = AutoPublishConfig(
            user_id=current_user.id,
            spreadsheet_id=spreadsheet_id,
            range_name=request.range_name,
            last_processed_row=0,
            is_active=request.is_active,
            publication_mode=request.publication_mode,
            real_publication_confirmed=request.real_publication_confirmed,
        )
        db.add(config)
    db.commit()
    db.refresh(config)
    return AutoPublishConfigResponse(
        id=config.id,
        spreadsheet_id=config.spreadsheet_id,
        range_name=config.range_name,
        last_processed_row=config.last_processed_row,
        is_active=config.is_active,
        publication_mode=config.publication_mode or "SIMULATION",
        real_publication_confirmed=bool(config.real_publication_confirmed),
    )


async def _get_google_service(
    current_user: User,
    oauth_service: OAuthService,
    db: Session,
):
    """Initialise le service Google Sheets pour l'utilisateur courant."""
    # Une connexion dont le statut affiché est EXPIRED reste exploitable : son
    # refresh token permet de régénérer l'access token. Seules les connexions
    # révoquées définitivement (REVOKED/FAILED) exigent une reconnexion.
    google_connection = oauth_service.get_publishable_connection(
        current_user.id, "google", db=db
    )
    if not google_connection:
        raise HTTPException(
            status_code=400,
            detail="Connexion Google non trouvée. Connectez-vous dans l'onglet Authentification.",
        )
    try:
        access_token = oauth_service.decrypt_token(google_connection.access_token_cipher)
        refresh_token = (
            oauth_service.decrypt_token(google_connection.refresh_token_cipher)
            if google_connection.refresh_token_cipher
            else None
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Impossible de déchiffrer les tokens Google: {e}",
        ) from e

    service = await google_sheets_service.initialize_service(
        access_token,
        refresh_token,
        db=db,
        connection=google_connection,
    )
    if not service:
        raise HTTPException(
            status_code=500,
            detail="Impossible d'initialiser le service Google Sheets.",
        )
    return service


@router.get("/spreadsheet/{spreadsheet_id}")
async def get_spreadsheet_info(
    spreadsheet_id: str,
    current_user: User = Depends(get_current_user),
    oauth_service: OAuthService = Depends(get_oauth_service),
    db: Session = Depends(get_db),
):
    """Récupère les informations d'un spreadsheet Google Sheets."""
    try:
        service = await _get_google_service(current_user, oauth_service, db)
        info = await google_sheets_service.get_spreadsheet_info(service, spreadsheet_id)
        if "error" in info:
            raise HTTPException(status_code=400, detail=info["error"])
        return SpreadsheetResponse(success=True, data=info)
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Erreur get_spreadsheet_info: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur inattendue: {e}") from e


@router.post("/spreadsheet/{spreadsheet_id}/data")
async def get_spreadsheet_data(
    spreadsheet_id: str,
    request: SpreadsheetRequest,
    current_user: User = Depends(get_current_user),
    oauth_service: OAuthService = Depends(get_oauth_service),
    db: Session = Depends(get_db),
):
    """Récupère et analyse les données Document 0 depuis Google Sheets."""
    logger.info(
        "Lecture Google Sheets: id=%s range=%s",
        spreadsheet_id,
        request.range_name,
    )
    try:
        service = await _get_google_service(current_user, oauth_service, db)
        result: GoogleSheetsParseResult = await google_sheets_service.get_spreadsheet_data(
            service,
            spreadsheet_id,
            request.range_name or "A:AF",
        )
        if result.errors:
            raise HTTPException(
                status_code=400,
                detail=f"Erreur lors de la lecture des données: {'; '.join(result.errors)}",
            )

        data = {
            "spreadsheet_id": result.spreadsheet_id,
            "sheet_name": result.sheet_name,
            "total_rows": result.total_rows,
            "valid_rows": result.valid_rows,
            "rows": [excel_row_to_preview(r) for r in result.excel_rows],
            "skipped_rows": result.skipped_rows,
            "warnings": result.warnings,
        }
        return SpreadsheetResponse(success=True, data=data)
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Erreur get_spreadsheet_data: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur inattendue: {e}") from e


@router.post("/spreadsheet/{spreadsheet_id}/validate")
async def validate_spreadsheet_data(
    spreadsheet_id: str,
    request: SpreadsheetRequest,
    current_user: User = Depends(get_current_user),
    oauth_service: OAuthService = Depends(get_oauth_service),
    db: Session = Depends(get_db),
):
    """Vérifie la conformité Document 0 sans démarrer de batch."""
    try:
        service = await _get_google_service(current_user, oauth_service, db)
        result = await google_sheets_service.get_spreadsheet_data(
            service, spreadsheet_id, request.range_name or "A:AF"
        )
        if request.selected_rows:
            selected = set(request.selected_rows)
            result.excel_rows = [row for row in result.excel_rows if row.row_number in selected]
            result.valid_rows = len(result.excel_rows)
        return SpreadsheetResponse(success=not result.errors and bool(result.excel_rows), data=_compliance_data(result))
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Erreur validate_spreadsheet_data: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur inattendue: {exc}") from exc


@router.post("/spreadsheet/{spreadsheet_id}/process")
async def process_spreadsheet_data(
    spreadsheet_id: str,
    request: SpreadsheetRequest,
    current_user: User = Depends(get_current_user),
    oauth_service: OAuthService = Depends(get_oauth_service),
    db: Session = Depends(get_db),
):
    """
    Lance le Pipeline V2 sur les lignes sélectionnées du Google Sheet.
    """
    try:
        service = await _get_google_service(current_user, oauth_service, db)
        result: GoogleSheetsParseResult = await google_sheets_service.get_spreadsheet_data(
            service,
            spreadsheet_id,
            request.range_name or "A:AF",
        )
        if result.errors:
            raise HTTPException(
                status_code=400,
                detail=f"Erreur lecture sheet: {'; '.join(result.errors)}",
            )

        rows_to_process = result.excel_rows
        if request.selected_rows:
            selected = set(request.selected_rows)
            rows_to_process = [r for r in result.excel_rows if r.row_number in selected]

        if not rows_to_process:
            return BatchProcessResponse(success=True, batch_id=None, total=0, errors=["Aucune ligne à traiter"])

        file_bytes = rows_to_xlsx_bytes(rows_to_process)
        video_settings = db.query(VideoSettings).filter(
            VideoSettings.user_id == current_user.id
        ).first()
        publication_mode = (video_settings.publication_mode if video_settings else "SIMULATION") or "SIMULATION"
        orchestrator = PipelineOrchestrator()
        batch_id = await orchestrator.prepare_batch(
            file_bytes=file_bytes,
            filename=f"google_sheets_{spreadsheet_id}.xlsx",
            user_id=str(current_user.id),
            db=db,
            publication_mode=publication_mode,
            real_publication_confirmed=publication_mode == "REAL_ALLOWED",
            source="google_sheets_review",
        )

        logger.info(
            "Pipeline V2 lancé depuis Google Sheets — batch_id=%s rows=%d sheet=%s",
            batch_id,
            len(rows_to_process),
            spreadsheet_id,
        )
        return BatchProcessResponse(success=True, batch_id=batch_id, total=len(rows_to_process), errors=[])

    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Erreur process_spreadsheet_data: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors du traitement: {e}") from e
