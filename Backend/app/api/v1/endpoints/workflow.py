"""
Endpoints API pour l'orchestration globale du workflow de production vidéo.
Ce fichier centralise les étapes de haut niveau : ingestion de documents, 
génération de scripts (IA), production vidéo et publication sur les réseaux sociaux.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel
import logging

from app.core.db import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.enums import Platform, VideoStatus
from app.services.workflow_orchestrator import workflow_orchestrator
from app.crud.project import get_project
from app.crud.script_version import get_latest_script_version
from app.crud.video_version import get_latest_video_version
from app.core.minio_client import get_presigned_url

logger = logging.getLogger(__name__)
router = APIRouter()

# --- Modèles de données pour les requêtes ---

class IngestionRequest(BaseModel):
    """Payload pour l'extraction de connaissances à partir de documents."""
    project_id: str
    source_documents: List[dict]

class ScriptGenerationRequest(BaseModel):
    """Payload pour déclencher la rédaction du script par l'IA."""
    project_id: str

class VideoGenerationRequest(BaseModel):
    """Payload pour passer du script validé au rendu vidéo final."""
    project_id: str
    script_version_id: str
    # [MIGRATION V2] Removed — replaced by PipelineV2 (MoviePy local composer)
    # provider default was "sora" — now None, routed via WorkflowOrchestrator
    provider: Optional[str] = None
    voice: Optional[str] = None     

class PublicationRequest(BaseModel):
    """Payload pour le partage sur les réseaux sociaux."""
    project_id: str
    video_version_id: int
    platforms: List[Platform]
    scheduled_time: Optional[datetime] = None

# --- Endpoints d'Orchestration ---

@router.post("/ingest")
def ingest_documents(
    request: IngestionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Étape 1 : Analyse les documents fournis pour en extraire les points clés.
    Prépare le contexte pour la future génération de script.
    """
    project = get_project(db, request.project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=404, detail="Projet non trouvé.")
    
    success = workflow_orchestrator.run_ingestion(db, request.project_id, request.source_documents)
    if not success:
        raise HTTPException(status_code=500, detail="Échec de l'analyse documentaire.")
    
    return {"message": "Données sources intégrées avec succès."}

@router.post("/generate-script")
async def generate_script(
    request: ScriptGenerationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Étape 2 : Sollicite l'IA pour rédiger une proposition de script (scènes, narrations, visuels).
    """
    project = get_project(db, request.project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=404, detail="Projet introuvable.")
    
    script_version = await workflow_orchestrator.generate_script(db, request.project_id)
    if not script_version:
        raise HTTPException(status_code=500, detail="L'IA n'a pas pu générer de script cohérent.")
    
    return {"message": "Script IA généré.", "script_version_id": script_version.id}

@router.post("/generate-video")
def generate_video(
    request: VideoGenerationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Étape 3 : Lance la production technique de la vidéo (rendu).
    Vérifie au préalable que le script a été validé par l'utilisateur.
    """
    project = get_project(db, request.project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=404, detail="Accès refusé.")
    
    try:
        video_version = workflow_orchestrator.generate_video(
            db, 
            request.project_id, 
            request.script_version_id,
            provider=request.provider,
            voice=request.voice
        )
    except HTTPException:
        raise 
    except Exception as e:
        logger.error(f"Erreur de rendu vidéo : {e}", exc_info=True)
        error_msg = str(e)
        error_msg_lower = error_msg.lower()
        if "quota" in error_msg_lower or "credit" in error_msg_lower or "429" in error_msg_lower or "402" in error_msg_lower or "insufficient" in error_msg_lower or "payment" in error_msg_lower:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                # [MIGRATION V2] Removed — replaced by PipelineV2 (MoviePy local composer)
                # Message previously mentioned "OpenAI Sora / JSON2Video"
                detail="Vos crédits de génération sont épuisés ou votre quota est dépassé. Veuillez vérifier vos comptes d'API."
            )
        # Transmettre le détail de l'erreur API (ex: clé invalide 401, mauvais paramètres) au lieu d'un 500 générique
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Erreur du fournisseur de rendu : {error_msg}"
        )

    if not video_version:
        # Diagnostic détaillé en cas de retour vide
        from app.models.script_version import ScriptVersion
        sv = db.query(ScriptVersion).filter(ScriptVersion.id == request.script_version_id).first()
        if not sv or not sv.is_validated:
             raise HTTPException(status_code=400, detail="Validation du script requise avant production.")
        raise HTTPException(status_code=500, detail="Réponse vide du service de rendu.")

    return {"message": "Production vidéo lancée.", "video_version_id": video_version.id}

@router.post("/publish")
def publish_video(
    request: PublicationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Étape 4 : Diffuse la vidéo finale sur les comptes sociaux connectés (YouTube, LinkedIn, etc.).
    """
    project = get_project(db, request.project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=404, detail="Projet inconnu.")
    
    publications = workflow_orchestrator.publish_or_schedule(
        db, 
        request.project_id, 
        request.video_version_id,
        request.platforms,
        request.scheduled_time
    )
    
    if not publications:
        raise HTTPException(status_code=500, detail="Échec de la file d'attente de publication.")
    
    return {
        "message": "Envoi programmé ou effectué.", 
        "publications": [{"id": pub.id, "platform": pub.platform} for pub in publications]
    }

@router.get("/status/{project_id}")
def get_project_status(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Fournit un état récapitulatif de l'avancement du projet.
    Inclut les URLs des dernières versions de scripts et de vidéos.
    """
    project = get_project(db, project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=404, detail="Projet introuvable.")
    
    latest_script = get_latest_script_version(db, project_id)
    latest_video = get_latest_video_version(db, project_id)
    
    # Rafraîchissement automatique du statut si un rendu est en cours
    if latest_video and latest_video.status in (VideoStatus.PROCESSING, VideoStatus.GENERATING):
        updated_video = workflow_orchestrator.check_video_status(db, latest_video.id)
        if updated_video:
            latest_video = updated_video
    
    # Préparation de l'URL sécurisée pour le lecteur vidéo
    video_display_url = None
    if latest_video:
        video_display_url = latest_video.video_url
        
        # Pour les fichiers MinIO/S3 locaux, on génère une URL temporaire valide 24h
        # [MIGRATION V2] Removed — replaced by PipelineV2 (MoviePy local composer)
        # Removed: check for provider != "json2video" (JSON2Video no longer used)
        if (
            latest_video.status == VideoStatus.READY 
            and latest_video.bucket_name not in ("internal", "database_fallback", "MYSQL_INTERNAL")
            and not (latest_video.video_url and (latest_video.video_url.startswith("http://") or latest_video.video_url.startswith("https://")) and "localhost" not in latest_video.video_url and "127.0.0.1" not in latest_video.video_url)
        ):
            try:
                object_name = f"videos/{latest_video.project_id}/{latest_video.id}.mp4"
                fresh_url = get_presigned_url(latest_video.bucket_name, object_name, expires_seconds=3600*24)
                if fresh_url: video_display_url = fresh_url
            except Exception:
                logger.warning("Échec de génération d'URL présignée.")


    return {
        "project_id": project_id,
        "project_status": project.status,
        "latest_script": {
            "id": latest_script.id,
            "version": latest_script.version,
            "is_validated": latest_script.is_validated,
            "created_at": latest_script.created_at
        } if latest_script else None,
        "latest_video": {
            "id": latest_video.id,
            "version": latest_video.version,
            "status": latest_video.status,
            "video_url": video_display_url,
            "provider": latest_video.provider,
            "created_at": latest_video.created_at
        } if latest_video else None
    }


# Stream video moved to main.py to handle routing more reliably
