"""
Endpoints API pour l'intégration Google Sheets.
Remplace l'upload Excel par la lecture directe depuis Google Sheets.
Gère l'authentification OAuth, la lecture des données, le traitement batch
et la configuration d'auto-publication depuis les spreadsheets.
"""

from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from typing import Dict, Any, Optional, List
from pydantic import BaseModel
import uuid
import os
import logging
from datetime import datetime
from sqlalchemy.orm import Session

from app.services.google_sheets_service import google_sheets_service, GoogleSheetsParseResult
from app.services.oauth_service import OAuthService
from app.api.deps import get_current_user, get_oauth_service, get_db
from app.models.user import User
from app.models.project import Project
from app.models.generation_params import GenerationParams
from app.models.video_version import VideoVersion
from app.models.script_version import ScriptVersion
from app.models.social_oauth import SocialPost
from app.models.auto_publish_config import AutoPublishConfig
from app.models.enums import VideoStatus, WorkflowStatus
from app.api.v1.endpoints.batch import generate_batch_video_bg

logger = logging.getLogger(__name__)

router = APIRouter()

class SpreadsheetRequest(BaseModel):
    range_name: Optional[str] = "A:Z"  # Par défaut, toutes les colonnes
    selected_rows: Optional[List[int]] = None

class BatchJobResult(BaseModel):
    row_number: int
    titre: str
    project_id: str
    status: str
    error: Optional[str] = None

class BatchProcessResponse(BaseModel):
    success: bool = True
    jobs: List[BatchJobResult]
    total: int
    errors: List[str]

class SpreadsheetResponse(BaseModel):
    success: bool
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None

class AutoPublishConfigRequest(BaseModel):
    range_name: str = "A:Z"
    is_active: bool = True

class AutoPublishConfigResponse(BaseModel):
    id: str
    spreadsheet_id: str
    range_name: str
    last_processed_row: int
    is_active: bool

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
    oauth_service: OAuthService = Depends(get_oauth_service)
):
    """Génère l'URL d'authentification Google"""
    # Scopes pour Google Sheets (lecture seule)
    scopes = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
    auth_info = oauth_service.get_google_auth_url(scopes=scopes)
    return GoogleAuthResponse(**auth_info)

@router.post("/auth/callback")
async def google_auth_callback(
    request: GoogleCallbackRequest,
    current_user: User = Depends(get_current_user),
    oauth_service: OAuthService = Depends(get_oauth_service)
):
    """Gère le callback d'authentification Google"""
    logger.info(f"🔑 Callback Google reçu pour user {current_user.id}")
    # 1. Échanger le code contre un token
    token_data = await oauth_service.exchange_google_code_for_token(
        code=request.code,
        state=request.state,
        code_verifier=request.code_verifier
    )
    
    if not token_data:
        logger.error(f"❌ Échec échange code Google pour user {current_user.id}")
        raise HTTPException(status_code=400, detail="Échec de l'échange du code Google")
        
    # 2. Sauvegarder la connexion
    success = await oauth_service.save_google_connection(current_user.id, token_data)
    
    if not success:
        logger.error(f"❌ Erreur sauvegarde connexion Google pour user {current_user.id}")
        raise HTTPException(status_code=500, detail="Erreur lors de la sauvegarde de la connexion Google")
        
    logger.info(f"✅ Connexion Google réussie pour user {current_user.id}")
    return {"success": True, "message": "Connexion Google réussie"}

@router.get("/connections")
async def get_google_connections(
    current_user: User = Depends(get_current_user),
    oauth_service: OAuthService = Depends(get_oauth_service)
):
    """
    Récupère les connexions Google de l'utilisateur
    """
    connections = oauth_service.get_user_connections(current_user.id, "google")
    return {
        "success": True,
        "connections": [
            {
                "id": c.id,
                "platform": c.provider_name,
                "created_at": c.created_at.isoformat() if c.created_at else None,
                "expires_at": c.token_expires_at.isoformat() if c.token_expires_at else None,
                "is_active": c.connection_status == "CONNECTED"
            } for c in connections
        ]
    }

@router.delete("/connections/{connection_id}")
async def delete_google_connection(
    connection_id: str,
    current_user: User = Depends(get_current_user),
    oauth_service: OAuthService = Depends(get_oauth_service)
):
    """
    Supprime une connexion Google
    """
    success = oauth_service.delete_connection(connection_id, current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Connexion non trouvée")
    return {"success": True, "message": "Connexion supprimée"}

@router.get("/spreadsheet/{spreadsheet_id}/auto-publish", response_model=Optional[AutoPublishConfigResponse])
async def get_auto_publish_config(
    spreadsheet_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Récupère la configuration d'auto-publication pour cette feuille"""
    config = db.query(AutoPublishConfig).filter(
        AutoPublishConfig.user_id == current_user.id,
        AutoPublishConfig.spreadsheet_id == spreadsheet_id
    ).first()
    
    if not config:
        return None
        
    return AutoPublishConfigResponse(
        id=config.id,
        spreadsheet_id=config.spreadsheet_id,
        range_name=config.range_name,
        last_processed_row=config.last_processed_row,
        is_active=config.is_active
    )

@router.post("/spreadsheet/{spreadsheet_id}/auto-publish", response_model=AutoPublishConfigResponse)
async def set_auto_publish_config(
    spreadsheet_id: str,
    request: AutoPublishConfigRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Active ou met à jour la configuration d'auto-publication pour cette feuille"""
    config = db.query(AutoPublishConfig).filter(
        AutoPublishConfig.user_id == current_user.id,
        AutoPublishConfig.spreadsheet_id == spreadsheet_id
    ).first()
    
    if config:
        config.range_name = request.range_name
        config.is_active = request.is_active
    else:
        config = AutoPublishConfig(
            user_id=current_user.id,
            spreadsheet_id=spreadsheet_id,
            range_name=request.range_name,
            last_processed_row=0,
            is_active=request.is_active
        )
        db.add(config)
        
    db.commit()
    db.refresh(config)
    
    return AutoPublishConfigResponse(
        id=config.id,
        spreadsheet_id=config.spreadsheet_id,
        range_name=config.range_name,
        last_processed_row=config.last_processed_row,
        is_active=config.is_active
    )

@router.get("/spreadsheet/{spreadsheet_id}")
async def get_spreadsheet_info(
    spreadsheet_id: str,
    current_user: User = Depends(get_current_user),
    oauth_service: OAuthService = Depends(get_oauth_service),
    db: Session = Depends(get_db)
):
    """
    Récupère les informations d'un spreadsheet Google Sheets
    """
    try:
        # Récupérer les tokens Google de l'utilisateur
        google_connection = oauth_service.get_user_connection(current_user.id, "google", db=db)
        if not google_connection:
            raise HTTPException(
                status_code=400,
                detail="Connexion Google non trouvée. Veuillez d'abord vous connecter avec Google dans l'onglet Authentification."
            )
        
        # Déchiffrer le token d'accès et le refresh_token
        try:
            access_token = oauth_service.decrypt_token(google_connection.access_token_cipher)
            refresh_token = (
                oauth_service.decrypt_token(google_connection.refresh_token_cipher)
                if google_connection.refresh_token_cipher else None
            )
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Impossible de déchiffrer les tokens Google: {str(e)}"
            )
        
        # Initialiser le service Google Sheets (avec refresh_token pour renouvellement auto)
        service = await google_sheets_service.initialize_service(
            access_token, 
            refresh_token, 
            db=db, 
            connection=google_connection
        )
        if not service:
            raise HTTPException(
                status_code=500,
                detail="Impossible d'initialiser le service Google Sheets. Verifiez votre connexion Google."
            )
        
        # Récupérer les informations du spreadsheet
        info = await google_sheets_service.get_spreadsheet_info(service, spreadsheet_id)
        
        if "error" in info:
            raise HTTPException(status_code=400, detail=info["error"])
        
        return SpreadsheetResponse(success=True, data=info)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur get_spreadsheet_info: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur inattendue: {str(e)}")

@router.post("/spreadsheet/{spreadsheet_id}/data")
async def get_spreadsheet_data(
    spreadsheet_id: str,
    request: SpreadsheetRequest,
    current_user: User = Depends(get_current_user),
    oauth_service: OAuthService = Depends(get_oauth_service),
    db: Session = Depends(get_db)
):
    """
    Récupère et analyse les données d'un spreadsheet Google Sheets
    pour la génération vidéo en masse
    """
    logger.info(f"📊 Demande de lecture Google Sheets: id={spreadsheet_id}, range={request.range_name}")
    try:
        # Récupérer les tokens Google de l'utilisateur
        google_connection = oauth_service.get_user_connection(current_user.id, "google", db=db)
        if not google_connection:
            logger.warning(f"❌ Connexion Google non trouvée pour user {current_user.id}")
            raise HTTPException(
                status_code=400,
                detail="Connexion Google non trouvée. Veuillez d'abord vous connecter avec Google dans l'onglet Authentification."
            )
        
        # Déchiffrer le token d'accès et le refresh_token
        try:
            access_token = oauth_service.decrypt_token(google_connection.access_token_cipher)
            refresh_token = (
                oauth_service.decrypt_token(google_connection.refresh_token_cipher)
                if google_connection.refresh_token_cipher else None
            )
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Impossible de déchiffrer les tokens Google: {str(e)}"
            )
        
        # Initialiser le service Google Sheets (avec refresh_token pour renouvellement auto)
        service = await google_sheets_service.initialize_service(
            access_token, 
            refresh_token, 
            db=db, 
            connection=google_connection
        )
        if not service:
            logger.error(f"❌ Échec initialisation service Google Sheets pour user {current_user.id}")
            raise HTTPException(
                status_code=500,
                detail="Impossible d'initialiser le service Google Sheets. Verifiez votre connexion Google."
            )
        
        # Récupérer et analyser les données
        logger.info(f"🔍 Lecture des données Google Sheets pour id={spreadsheet_id}...")
        result: GoogleSheetsParseResult = await google_sheets_service.get_spreadsheet_data(
            service,
            spreadsheet_id, 
            request.range_name
        )
        
        if result.errors:
            logger.error(f"❌ Erreur lors de la lecture Google Sheets: {result.errors}")
            raise HTTPException(
                status_code=400,
                detail=f"Erreur lors de la lecture des données: {'; '.join(result.errors)}"
            )
        
        # Convertir les données pour le frontend
        data = {
            "spreadsheet_id": result.spreadsheet_id,
            "sheet_name": result.sheet_name,
            "total_rows": result.total_rows,
            "valid_rows": result.valid_rows,
            "rows": [
                {
                    "row_number": r.row_number,
                    "script": r.script,
                    "date_publication": r.date_publication,
                    "heure_publication": r.heure_publication,
                    "titre": r.titre,
                    "plateforme": r.plateforme,
                    "format": r.format,
                    "warnings": r.warnings
                } for r in result.rows
            ],
            "warnings": result.warnings
        }
        
        return SpreadsheetResponse(success=True, data=data)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur get_spreadsheet_data: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur inattendue: {str(e)}")

@router.post("/spreadsheet/{spreadsheet_id}/process")
async def process_spreadsheet_data(
    spreadsheet_id: str,
    request: SpreadsheetRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    oauth_service: OAuthService = Depends(get_oauth_service),
    db: Session = Depends(get_db)
):
    """
    Lance le traitement des données Google Sheets : crée les projets et lance la génération en arrière-plan
    """
    try:
        # Récupérer les tokens Google de l'utilisateur
        google_connection = oauth_service.get_user_connection(current_user.id, "google", db=db)
        if not google_connection:
            raise HTTPException(
                status_code=400,
                detail="Connexion Google non trouvée."
            )
        
        access_token = oauth_service.decrypt_token(google_connection.access_token_cipher)
        refresh_token = (
            oauth_service.decrypt_token(google_connection.refresh_token_cipher)
            if google_connection.refresh_token_cipher else None
        )
        
        # Initialiser le service Google Sheets
        service = await google_sheets_service.initialize_service(
            access_token, 
            refresh_token, 
            db=db, 
            connection=google_connection
        )
        if not service:
            raise HTTPException(
                status_code=500,
                detail="Impossible d'initialiser le service Google Sheets."
            )
            
        # Analyser les données
        result: GoogleSheetsParseResult = await google_sheets_service.get_spreadsheet_data(
            service,
            spreadsheet_id, 
            request.range_name
        )
        
        if result.errors:
            raise HTTPException(status_code=400, detail=f"Erreur lecture sheet: {'; '.join(result.errors)}")
        
        # Filtrer les lignes si sélectionnées
        rows_to_process = result.rows
        if request.selected_rows:
            rows_to_process = [r for r in result.rows if r.row_number in request.selected_rows]
            
        if not rows_to_process:
            return BatchProcessResponse(success=True, jobs=[], total=0, errors=["Aucune ligne à traiter"])
            
        jobs = []
        errors = []
        
        for row in rows_to_process:
            try:
                # Création automatique du projet
                project_id = str(uuid.uuid4())
                
                # Normaliser les plateformes (peuvent être multiples séparées par virgule)
                raw_platf = row.plateforme
                platforms_raw = [p.strip() for p in raw_platf.replace(",", " ").split()]
                PLATFORM_NORMALIZE = {
                    "tiktok": "tiktok", "TIKTOK": "tiktok",
                    "youtube": "youtube", "YOUTUBE": "youtube",
                    "linkedin": "linkedin", "LINKEDIN": "linkedin",
                }
                platforms = []
                for p in platforms_raw:
                    norm = PLATFORM_NORMALIZE.get(p, p.lower())
                    if norm in ["tiktok", "youtube", "linkedin"]:
                        platforms.append(norm)
                
                if not platforms:
                    platforms = ["linkedin"] # Default
                
                # Gérer la date de publication pour la planification
                scheduled_dt = None
                if row.date_publication:
                    try:
                        # Le Google Sheet fournit une date/heure "locale" (sans timezone).
                        # On la convertit en UTC "naïf" pour stockage en base.
                        from zoneinfo import ZoneInfo
                        from app.core.config import settings
                        local_tz = ZoneInfo(getattr(settings, "APP_TIMEZONE", "UTC") or "UTC")
                        dt_local = datetime.fromisoformat(row.date_publication)
                        if dt_local.tzinfo is None:
                            dt_local = dt_local.replace(tzinfo=local_tz)
                        scheduled_dt = dt_local.astimezone(__import__("datetime").timezone.utc).replace(tzinfo=None)
                    except ValueError:
                        # Si ce n'est pas de l'ISO, on ignore ou on pourrait essayer d'autres formats
                        pass

                # 1. Créer le projet
                project = Project(
                    id=project_id,
                    name=row.titre or f"Vidéo {row.row_number}",
                    user_id=current_user.id,
                    status=WorkflowStatus.SCRIPT_VALIDATED, # Directement validé
                    platforms=platforms
                )
                db.add(project)
                
                # 2. Créer les paramètres de génération
                gen_params = GenerationParams(
                    project_id=project_id,
                    format=row.format or "LANDSCAPE_HD",
                    duration_target_sec=30, # Par défaut
                    editorial_style="Inbound marketing",
                    objective="Génération de leads"
                )
                db.add(gen_params)
                
                # 3. Créer la version de script
                script_version = ScriptVersion(
                    project_id=project_id,
                    version=1,
                    content=row.script,
                    is_validated=True
                )
                db.add(script_version)
                
                # 4. Créer la version vidéo initiale
                video_version = VideoVersion(
                    project_id=project_id,
                    version=1,
                    provider="json2video",
                    status=VideoStatus.PROCESSING,
                    bucket_name=os.getenv("MINIO_BUCKET", "videos")
                )
                db.add(video_version)
                db.flush() # Nécessaire pour générer l'ID de video_version avant d'en créer les SocialPosts

                # 5. Créer les SocialPosts si planifiés ou pour publication auto
                for platform in platforms:
                    post = SocialPost(
                        project_id=project_id,
                        video_version_id=video_version.id,
                        user_id=current_user.id,
                        provider_name=platform,
                        status="pending",
                        scheduled_at=scheduled_dt
                    )
                    db.add(post)

                # 5 BIS. Commit indispensable avant la tâche de fond
                db.commit()

                # 6. Lancer la génération en arrière-plan
                background_tasks.add_task(
                    generate_batch_video_bg,
                    str(video_version.id),
                    project_id,
                    current_user.id,
                    row.script,
                    row.format or "LANDSCAPE_HD",
                    "fr-FR-DeniseNeural" # Voix par défaut
                )

                jobs.append(BatchJobResult(
                    row_number=row.row_number,
                    titre=row.titre,
                    project_id=project_id,
                    status="Processing"
                ))

            except Exception as e:
                db.rollback()
                logger.error(f"Erreur ligne {row.row_number}: {e}")
                errors.append(f"Ligne {row.row_number}: {str(e)}")

        
        return BatchProcessResponse(success=True, jobs=jobs, total=len(jobs), errors=errors)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erreur process_spreadsheet_data: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erreur lors du traitement: {str(e)}")
