"""
Module de traitement en masse pour la création de projets vidéo via Excel.
Permet d'uploader un fichier Excel, d'en extraire les données pour générer 
plusieurs vidéos et planifier des publications sociales en une seule opération.
"""
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, BackgroundTasks, Form
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel
import uuid
import json
import os
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

from app.core.db import get_db
from app.api.deps import get_current_user
from app.models.user import User as UserModel
from app.models.project import Project
from app.models.generation_params import GenerationParams
from app.models.video_version import VideoVersion
from app.models.enums import VideoStatus, WorkflowStatus
from app.services.video_generation.json2video import JSON2VideoProvider
from app.models.company_branding import CompanyBranding
from app.services.excel_batch_service import parse_excel_file, ExcelRow
from app.models.script_version import ScriptVersion
from app.models.social_oauth import SocialPost
from app.api.v1.endpoints.json2video import generate_json2video_video

router = APIRouter()

# ─── Schémas de données Pydantic ─────────────────────────────────────────────

class ExcelRowPreview(BaseModel):
    """Représentation simplifiée d'une ligne Excel pour l'aperçu utilisateur."""
    row_number: int
    titre: str
    script: str
    date_publication: Optional[str]
    heure_publication: Optional[str] = None
    plateforme: str
    format: str
    warnings: List[str]

class ExcelPreviewResponse(BaseModel):
    """Résultat de l'analyse initiale du fichier Excel."""
    rows: List[ExcelRowPreview]
    errors: List[str]
    warnings: List[str]
    total_rows: int
    valid_rows: int

class BatchJobResult(BaseModel):
    """Résultat individuel pour chaque ligne traitée."""
    row_number: int
    titre: str
    project_id: str
    status: str
    error: Optional[str] = None

class BatchProcessResponse(BaseModel):
    """Réponse globale résumant le succès ou l'échec de l'import de masse."""
    jobs: List[BatchJobResult]
    total: int
    errors: List[str]

# ─── Endpoints ───────────────────────────────────────────────────────────────

@router.post("/excel-upload", response_model=ExcelPreviewResponse)
async def excel_upload_preview(
    file: UploadFile = File(...),
    current_user: UserModel = Depends(get_current_user),
):
    """
    Analyse un fichier Excel et retourne un aperçu structuré de son contenu.
    Aucune donnée n'est créée en base de données à cette étape.
    Cela permet à l'utilisateur de valider le format et de voir les éventuels 'warnings'.
    """
    content = await file.read()
    
    # Stockage temporaire pour debug si nécessaire
    temp_dir = "/tmp"
    if not os.path.exists(temp_dir):
        os.makedirs(temp_dir)
    with open(os.path.join(temp_dir, "last_upload.xlsx"), "wb") as f_out:
        f_out.write(content)

    # Analyse via le service dédié
    result = parse_excel_file(content, filename=file.filename or "")

    return ExcelPreviewResponse(
        rows=[
            ExcelRowPreview(
                row_number=r.row_number,
                titre=r.titre,
                script=r.script,
                date_publication=r.date_publication,
                heure_publication=r.heure_publication,
                plateforme=r.plateforme,
                format=r.format,
                warnings=r.warnings,
            )
            for r in result.rows
        ],
        errors=result.errors,
        warnings=result.warnings,
        total_rows=result.total_rows,
        valid_rows=result.valid_rows,
    )

@router.post("/excel-process", response_model=BatchProcessResponse)
async def excel_process(
    file: UploadFile = File(...),
    selected_rows: Optional[str] = Form(None),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    """
    Crée automatiquement des projets à partir du fichier Excel.
    Pour chaque ligne valide :
    1. Création du projet.
    2. Création des paramètres de génération.
    3. Enregistrement du script fourni.
    4. Planification optionnelle de publications sociales.
    5. Lancement de la génération vidéo en arrière-plan.
    """
    content = await file.read()
    parse_result = parse_excel_file(content, filename=file.filename or "")

    if parse_result.errors:
        raise HTTPException(status_code=422, detail=parse_result.errors[0])

    # Filtrage éventuel si l'utilisateur n'a sélectionné que certaines lignes
    if selected_rows:
        try:
            selected_ids = json.loads(selected_rows)
            if isinstance(selected_ids, list):
                selected_ids_set = {int(i) for i in selected_ids}
                parse_result.rows = [r for r in parse_result.rows if r.row_number in selected_ids_set]
        except Exception:
            raise HTTPException(status_code=422, detail="Format invalide pour selected_rows.")

    if not parse_result.rows:
        raise HTTPException(status_code=422, detail="Aucune ligne valide trouvée dans le fichier.")

    jobs: List[BatchJobResult] = []

    for row in parse_result.rows:
        try:
            project_id = str(uuid.uuid4())
            logger.info(f"Traitement Batch : Projet {project_id} (Ligne {row.row_number})")

            # 1. Établissement du Projet
            project = Project(
                id=project_id,
                name=row.titre,
                user_id=current_user.id,
                status=WorkflowStatus.SCRIPT_VALIDATED, # On considère le script Excel comme validé
                platforms=[row.plateforme],
            )
            db.add(project)

            # 2. Configuration des Paramètres de Génération
            gen_params = GenerationParams(
                project_id=project_id,
                format=row.format,
                duration_target_sec=30,   # Durée type pour les réseaux sociaux
                editorial_style="Inbound marketing",
                objective="Génération de leads",
            )
            db.add(gen_params)
            
            # 3. Sauvegarde du Script (issu de la colonne Excel)
            script_version = ScriptVersion(
                project_id=project_id,
                version=1,
                content=row.script,
                is_validated=True
            )
            db.add(script_version)
            
            # 4. État initial de lavidéo
            video_version = VideoVersion(
                project_id=project_id,
                version=1,
                provider="json2video",
                status=VideoStatus.PROCESSING,
                bucket_name=os.getenv("MINIO_BUCKET", "videos")
            )
            db.add(video_version)
            db.flush() # Récupération de l'ID pour les posts sociaux

            # 5. Planification Optionnelle des Publications Sociales
            raw_platf = row.plateforme or "LINKEDIN"
            platforms_list = [p.strip().lower() for p in raw_platf.replace(",", " ").split() if p.strip()]
            
            # Normalisation minimaliste des noms de plateformes
            PLATFORM_NORMALIZE = {
                "tiktok": "tiktok", "youtube": "youtube", "linkedin": "linkedin",
                "facebook": "linkedin", "instagram": "tiktok"
            }
            final_platforms = list(set(PLATFORM_NORMALIZE.get(p, p) for p in platforms_list))

            if row.date_publication:
                try:
                    from datetime import timezone
                    dt_obj = datetime.fromisoformat(row.date_publication)
                    if dt_obj.tzinfo:
                        dt_obj = dt_obj.astimezone(timezone.utc).replace(tzinfo=None)
                    
                    for plat in final_platforms:
                        post = SocialPost(
                            project_id=project_id,
                            video_version_id=video_version.id,
                            user_id=current_user.id,
                            provider_name=plat,
                            status="pending",
                            scheduled_at=dt_obj,
                            title=row.titre
                        )
                        db.add(post)
                except Exception as ex:
                    logger.warning(f"Échec planification posts ligne {row.row_number}: {ex}")

            # Commit indispensable AVANT l'envoi vers un worker asynchrone / background task
            db.commit()

            # 6. Déclenchement de la génération vidéo réelle
            background_tasks.add_task(
                generate_batch_video_bg,
                str(video_version.id),
                project_id,
                current_user.id,
                row.script,
                row.format,
                "fr-FR-DeniseNeural" # Voix française par défaut
            )

            jobs.append(BatchJobResult(
                row_number=row.row_number,
                titre=row.titre,
                project_id=project_id,
                status="pending",
            ))

        except Exception as e:
            logger.error(f"Erreur fatale ligne {row.row_number}: {e}", exc_info=True)
            db.rollback()
            jobs.append(BatchJobResult(
                row_number=row.row_number,
                titre=row.titre,
                project_id="",
                status="error",
                error=str(e),
            ))
            continue

    return BatchProcessResponse(
        jobs=jobs,
        total=len(jobs),
        errors=parse_result.warnings,
    )


def generate_batch_video_bg(
    video_version_id: str,
    project_id: str,
    user_id: str,
    script_content: str,
    format_str: str,
    voice: str,
    branding: dict = None
):
    """
    Fonction exécutée en tâche de fond pour piloter le fournisseur de vidéo (JSON2Video).
    Gère la récupération du branding, l'appel à l'API et la mise à jour finale du statut.
    """
    import time
    from app.core.db import SessionLocal

    logger.info(f"[BGTask] Début du rendu global pour VideoVersion {video_version_id}")

    db = SessionLocal()
    try:
        # Attente active courte pour s'assurer de la présence des données (race condition commit)
        video_version = None
        for _ in range(5):
            video_version = db.query(VideoVersion).filter(VideoVersion.id == video_version_id).first()
            if video_version: break
            time.sleep(1)
            db.expire_all()

        if not video_version:
            logger.error(f"[BGTask] Échec : VideoVersion introuvable apès 5s")
            return

        # Passage du projet en mode génération active
        project = db.query(Project).filter(Project.id == project_id).first()
        if project:
            project.status = WorkflowStatus.VIDEO_GENERATING
            db.commit()

        api_key = os.getenv("JSON2VIDEO_API_KEY", "")
        gen_data = {
            "voice": voice,
            "duration_target_sec": 30
        }

        # Récupération de l'identité visuelle de l'utilisateur
        if branding:
            gen_data["branding"] = branding
        else:
            branding_obj = db.query(CompanyBranding).filter(CompanyBranding.user_id == user_id).first()
            if branding_obj:
                gen_data["branding"] = {
                    "company_name":   branding_obj.company_name,
                    "tagline":        branding_obj.tagline,
                    "website":        branding_obj.website,
                    "email":          branding_obj.email,
                    "phone":          branding_obj.phone,
                    "secondary_phone": branding_obj.secondary_phone,
                    "address":        branding_obj.address,
                    "logo_url":       branding_obj.logo_url,
                    "primary_color":  branding_obj.primary_color or "#ffffff",
                    "secondary_color": branding_obj.secondary_color or "#000000",
                    "text_color":      branding_obj.text_color or "#000000",
                    "background_color": branding_obj.background_color or "#ffffff",
                    "font_family":    branding_obj.font_family or "Roboto",
                }

        # Appel effectif au service de rendu
        provider = JSON2VideoProvider()
        job_id = provider.render_video(
            script_content=script_content,
            generation_params=gen_data,
            output_format=format_str
        )

        # Enregistrement du Job ID pour le suivi ultérieur du statut
        video_version.job_id = job_id
        video_version.status = VideoStatus.PROCESSING
        db.commit()
        logger.info(f"[BGTask] Succès : {video_version_id} -> PROCESSING (ID Job: {job_id})")

    except Exception as e:
        logger.error(f"[BGTask] Erreur Critique : {e}", exc_info=True)
        try:
            if video_version:
                video_version.status = VideoStatus.FAILED
                db.commit()
        except:
            pass
    finally:
        db.close()
