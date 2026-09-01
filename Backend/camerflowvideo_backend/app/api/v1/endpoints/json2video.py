"""
Endpoints API pour la génération de vidéos via le service tiers JSON2Video (ou Sora).
Gère l'orchestration des tâches de rendu en arrière-plan et le suivi du statut de production.
Une fois la vidéo prête, les métadonnées et l'URL finale sont enregistrées dans VideoVersion.
"""
from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional
from sqlalchemy.orm import Session
import os
import uuid
import logging
from datetime import datetime

from app.core.db import get_db
from app.services.json2video_service import json2video_service
from app.models.video_version import VideoVersion
from app.models.project import Project
from app.models.enums import VideoStatus

logger = logging.getLogger(__name__)

router = APIRouter()

class VideoGenerationRequest(BaseModel):
    """Paramètres pour lancer la création d'une vidéo à partir d'un script validé."""
    script: str = Field(..., description="Le script texte (scènes) à transformer en vidéo")
    project_id: str = Field(..., description="L'identifiant du projet parent")
    voice: str = Field(default="fr-FR-DeniseNeural", description="Identifiant de la voix de narration")
    resolution: str = Field(default="full-hd", description="Format de sortie (ex: full-hd, vertical-hd)")
    quality: str = Field(default="high", description="Niveau de qualité du rendu")
    use_json2video: bool = Field(default=True, description="Basculer entre JSON2Video et Sora (simulation)")

class VideoGenerationResponse(BaseModel):
    """Confirmation de la mise en file d'attente du rendu."""
    success: bool
    message: str
    video_version_id: Optional[str] = None
    project_id: Optional[str] = None
    provider: Optional[str] = None
    estimated_duration: Optional[int] = None

class VideoStatusResponse(BaseModel):
    """État actuel du processus de rendu chez le fournisseur."""
    success: bool
    status: str
    message: str
    video_url: Optional[str] = None
    progress: Optional[int] = None

@router.post("/generate", response_model=VideoGenerationResponse)
async def generate_video_from_script(
    request: VideoGenerationRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Déclenche le moteur de rendu vidéo.
    Cette opération est asynchrone : elle crée une entrée VideoVersion en état 'PROCESSING'
    puis lance une tâche de fond pour communiquer avec l'API externe.
    """
    try:
        # Vérifier que le projet existe
        project = db.query(Project).filter(Project.id == request.project_id).first()
        if not project:
            raise HTTPException(status_code=404, detail="Projet non trouvé")
        
        # Calculer le numéro de version
        last_version = db.query(VideoVersion).filter(
            VideoVersion.project_id == request.project_id
        ).order_by(VideoVersion.version.desc()).first()
        next_version = (last_version.version + 1) if last_version else 1
        
        # Créer une nouvelle version de vidéo
        video_version = VideoVersion(
            project_id=request.project_id,
            version=next_version,
            provider="json2video" if request.use_json2video else "sora",
            status=VideoStatus.PROCESSING,
            bucket_name=os.getenv("MINIO_BUCKET", "videos")
        )
        
        db.add(video_version)
        db.commit()
        db.refresh(video_version)
        
        # Lancer la génération en arrière-plan
        if request.use_json2video:
            background_tasks.add_task(
                generate_json2video_video,
                video_version.id,
                request.script,
                request.voice,
                request.resolution,
                request.quality
            )
            provider = "json2video"
        else:
            # Ici on pourrait appeler Sora, mais pour l'instant on simule
            background_tasks.add_task(
                generate_sora_video_simulation,
                video_version.id,
                request.script
            )
            provider = "sora"
        
        return VideoGenerationResponse(
            success=True,
            message=f"Génération de vidéo lancée avec {provider}",
            video_version_id=str(video_version.id),
            project_id=video_version.project_id,
            provider=provider,
            estimated_duration=120  # Estimation en secondes
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors de la génération: {str(e)}")

@router.get("/status/{video_version_id}", response_model=VideoStatusResponse)
async def get_video_generation_status(video_version_id: str, db: Session = Depends(get_db)):
    """
    Interroge l'API de JSON2Video pour connaître l'avancement réel du rendu.
    Si le rendu est fini, met à jour l'entrée VideoVersion avec l'URL finale.
    """
    try:
        video_version = db.query(VideoVersion).filter(VideoVersion.id == video_version_id).first()
        if not video_version:
            raise HTTPException(status_code=404, detail="Version de vidéo non trouvée")
        
        provider = video_version.provider or "unknown"
        
        if provider == "json2video" and video_version.job_id:
            # Vérifier le statut via JSON2Video
            try:
                status_data = await json2video_service.get_video_status(video_version.job_id)
                
                if status_data.get("success", False):
                    movie_data = status_data.get("movie", {})
                    video_status = movie_data.get("status", "unknown")
                    
                    if video_status in ["finished", "done"]:
                        # Mettre à jour la version avec l'URL de la vidéo
                        cdn_url = movie_data.get("url")
                        from app.services.local_video_service import save_video_to_local
                        local_url = save_video_to_local(cdn_url, video_version.project_id, video_version.id)

                        video_version.status = VideoStatus.READY
                        video_version.video_url = local_url
                        
                        from app.models.enums import WorkflowStatus
                        project = db.query(Project).filter(Project.id == video_version.project_id).first()
                        if project:
                            project.status = WorkflowStatus.VIDEO_READY

                        db.commit()

                        return VideoStatusResponse(
                            success=True,
                            status="READY",
                            message="Vidéo générée avec succès",
                            video_url=local_url,
                            progress=100
                        )

                    elif video_status == "error":
                        video_version.status = VideoStatus.FAILED
                        db.commit()
                        
                        return VideoStatusResponse(
                            success=False,
                            status="FAILED",
                            message="Erreur lors de la génération de la vidéo",
                            progress=0
                        )
                    else:
                        # En cours de traitement
                        video_version.status = VideoStatus.PROCESSING
                        db.commit()
                        return VideoStatusResponse(
                            success=True,
                            status="PROCESSING",
                            message="Vidéo en cours de génération",
                            progress=50  # Estimation
                        )
                else:
                    return VideoStatusResponse(
                        success=False,
                        status="failed",
                        message="Erreur lors de la vérification du statut",
                        progress=0
                    )
                    
            except Exception as e:
                # Erreur lors de la vérification du statut JSON2Video
                return VideoStatusResponse(
                    success=False,
                    status="error",
                    message=f"Erreur de statut: {str(e)}",
                    progress=0
                )
        else:
            # Pour Sora ou autres providers, retourner le statut de la base de données
            return VideoStatusResponse(
                success=True,
                status=video_version.status,
                message=f"Statut: {video_version.status}",
                video_url=video_version.video_url,
                progress=100 if video_version.status == "completed" else 50 if video_version.status == "processing" else 0
            )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors de la vérification du statut: {str(e)}")

@router.get("/voices")
async def get_available_voices():
    """
    Récupère le catalogue des voix de synthèse disponibles chez le fournisseur.
    """
    try:
        voices = await json2video_service.get_available_voices()
        return {"success": True, "voices": voices["voices"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors de la récupération des voix: {str(e)}")

# --- Fonctions de traitement asynchrone (Background Tasks) ---

async def generate_json2video_video(
    video_version_id: str,
    script: str,
    voice: str,
    resolution: str,
    quality: str
):
    """
    Tâche de fond effectuant l'appel de création à JSON2Video.
    Enregistre ensuite l'ID de projet externe fourni par le prestataire.
    """
    from app.core.db import SessionLocal
    
    db = SessionLocal()
    try:
        video_version = db.query(VideoVersion).filter(VideoVersion.id == video_version_id).first()
        if not video_version:
            return
        
        # Créer la vidéo avec JSON2Video
        result = await json2video_service.create_video_from_script(script, voice, resolution, quality)
        
        if result.get("success", False):
            # Mettre à jour avec le project_id de JSON2Video
            video_version.job_id = result.get("project")
            # Passer au statut PROCESSING
            from app.models.enums import VideoStatus
            video_version.status = VideoStatus.PROCESSING
            db.commit()
        else:
            video_version.status = "failed"
            db.commit()
            
    except Exception as e:
        # Marquer comme échoué en cas d'erreur
        video_version.status = "failed"
        db.commit()
        print(f"Erreur lors de la génération JSON2Video: {str(e)}")
    finally:
        db.close()

async def generate_sora_video_simulation(video_version_id: str, script: str):
    """
    Simule une attente de génération pour les besoins de démonstration ou tests Sora.
    """
    from app.core.db import SessionLocal
    import asyncio
    
    db = SessionLocal()
    try:
        video_version = db.query(VideoVersion).filter(VideoVersion.id == video_version_id).first()
        if not video_version:
            return
        
        # Simuler un temps de traitement
        await asyncio.sleep(10)
        
        # Simuler une URL de vidéo
        video_version.status = "completed"
        video_version.video_url = f"https://example.com/videos/{video_version_id}.mp4"
        db.commit()
        
    except Exception as e:
        video_version.status = "failed"
        db.commit()
        print(f"Erreur lors de la génération Sora: {str(e)}")
    finally:
        db.close()
