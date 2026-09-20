from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel, Field
from datetime import datetime
import io
import openpyxl
from zoneinfo import ZoneInfo

from app.core.config import settings
from app.core.db import get_db
from app.api.deps import get_current_active_user
from app.models.user import User
from app.schemas.project import ProjectCreate, ProjectResponse, ProjectUpdate, ProjectGenerationRequest, ProjectWithDetails
from app.crud import project as crud_project
from app.models.generation_params import GenerationParams
from app.models.script_version import ScriptVersion
from app.models import project as project_model
from app.services.workflow_orchestrator import workflow_orchestrator
from app.services.excel_importer import ExcelRowV2
from app.services.pipeline_orchestrator import PipelineOrchestrator

router = APIRouter()


class LinkedInMessageRequest(BaseModel):
    longueur_message: str = Field(pattern="^(court|développé)$")
    ton_souhaite: str = Field(min_length=1, max_length=500)
    date_publication: datetime
    script_version_id: Optional[str] = None
    terms: dict[str, str] = Field(default_factory=dict)
    force: bool = False


def _to_naive_app_datetime(value: datetime) -> datetime:
    """Convertit une datetime en heure applicative sans timezone pour Excel.

    openpyxl refuse les datetime timezone-aware. Les dates reçues par l'API
    peuvent toutefois contenir un offset (notamment le suffixe ``Z`` envoyé
    par le frontend), donc on les convertit d'abord dans le fuseau applicatif
    puis on retire le ``tzinfo`` avant de créer le fichier Excel.
    """
    if value.tzinfo is None:
        return value
    return value.astimezone(ZoneInfo(settings.APP_TIMEZONE)).replace(tzinfo=None)

@router.post("/", response_model=ProjectResponse)
def create_project(
    project_in: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Créer un nouveau projet pour l'utilisateur authentifié.
    Prend en entrée les informations de base du projet (nom, description).
    """
    return crud_project.create_project(db=db, project=project_in, user_id=current_user.id)

@router.get("/", response_model=List[ProjectResponse])
def read_projects(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Récupère la liste paginée des projets appartenant à l'utilisateur actuel.
    """
    return crud_project.get_projects(db, user_id=current_user.id, skip=skip, limit=limit)

@router.get("/{project_id}", response_model=ProjectWithDetails)
def read_project(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Récupère les détails d'un projet spécifique identifié par son UUID.
    Vérifie que le projet appartient bien à l'utilisateur.
    Enrichit avec les données du pipeline si disponible.
    """
    project = crud_project.get_project(db, project_id=project_id, user_id=current_user.id)
    if not project:
        raise HTTPException(status_code=404, detail="Projet non trouvé")
    # Enrichir avec les données du pipeline si disponible
    from app.models.pipeline import PipelineRow
    pipeline_row = db.query(PipelineRow).filter(PipelineRow.project_id == project_id).first()

    # Ajouter les champs pipeline aux attributs existants du projet
    if pipeline_row:
        project.pipeline_row_id = pipeline_row.id
        project.video_url = pipeline_row.video_url
        project.published_url = pipeline_row.published_url
        project.script = pipeline_row.script
    else:
        project.pipeline_row_id = None
        project.video_url = None
        project.published_url = None
        project.script = None

    return project

@router.put("/{project_id}", response_model=ProjectResponse)
@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: str,
    project_in: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Met à jour les informations d'un projet existant.
    Supporte les méthodes PUT et PATCH.
    """
    project = crud_project.update_project(db, project_id=project_id, project_update=project_in, user_id=current_user.id)
    if not project:
        raise HTTPException(status_code=404, detail="Projet non trouvé")
    return project

@router.put("/{project_id}/", response_model=ProjectResponse)
def update_project_with_slash(
    project_id: str,
    project_in: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Variante de mise à jour du projet acceptant un slash final dans l'URL.
    """
    project = crud_project.update_project(db, project_id=project_id, project_update=project_in, user_id=current_user.id)
    if not project:
        raise HTTPException(status_code=404, detail="Projet non trouvé")
    return project

@router.delete("/{project_id}", response_model=ProjectResponse)
def delete_project(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Supprime un projet de la base de données.
    L'action est filtrée par utilisateur pour des raisons de sécurité.
    """
    project = crud_project.delete_project(db, project_id=project_id, user_id=current_user.id)
    if not project:
        raise HTTPException(status_code=404, detail="Projet non trouvé")
    return project

@router.delete("/{project_id}/", response_model=ProjectResponse)
def delete_project_with_slash(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Variante de suppression du projet acceptant un slash final dans l'URL.
    """
    project = crud_project.delete_project(db, project_id=project_id, user_id=current_user.id)
    if not project:
        raise HTTPException(status_code=404, detail="Projet non trouvé")
    return project

@router.post("/{project_id}/generate")
async def generate_project_script(
    project_id: str,
    generation_in: ProjectGenerationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Lance le processus de génération de script pour un projet.
    1. Met à jour les paramètres de génération (format, durée, style, objectif).
    2. Utilise l'orchestrateur de workflow pour appeler l'IA et générer la première version du script.
    """
    # 1. Vérification sécurisée de l'accès au projet
    project = db.query(project_model.Project).filter(
        project_model.Project.id == project_id,
        project_model.Project.user_id == current_user.id
    ).first()

    if not project:
        raise HTTPException(status_code=400, detail="Projet non trouvé")

    # 2. Plateformes de destination : la cible est choisie à la création du
    # projet. On ne l'écrase que si le projet n'en a aucune, sinon un défaut
    # envoyé par le client remplacerait le choix de l'utilisateur.
    if not project.platforms:
        project.platforms = generation_in.platforms

    # 3. Mise à jour ou création (Upsert) des paramètres de génération spécifiques
    gen_params = db.query(GenerationParams).filter(GenerationParams.project_id == project_id).first()
    if not gen_params:
        gen_params = GenerationParams(
            project_id=project_id,
            format=generation_in.format,
            duration_target_sec=generation_in.duration,
            editorial_style=generation_in.style,
            objective=generation_in.objective,
            category=getattr(generation_in, 'category', 'LOGICIEL')
        )
        db.add(gen_params)
    else:
        gen_params.format = generation_in.format
        gen_params.duration_target_sec = generation_in.duration
        gen_params.editorial_style = generation_in.style
        gen_params.objective = generation_in.objective
        if hasattr(generation_in, 'category') and generation_in.category:
            gen_params.category = generation_in.category

    db.commit()

    # 4. L'entrée dans l'étape Script est idempotente. Une version existante
    # est toujours réutilisée ; seule la route /script/regenerate est autorisée
    # à demander explicitement une nouvelle génération IA.
    existing_version = (
        db.query(ScriptVersion)
        .filter(ScriptVersion.project_id == project_id)
        .order_by(ScriptVersion.version.desc())
        .first()
    )
    if existing_version:
        return {
            "status": "existing",
            "script_id": existing_version.id,
            "version": existing_version.version,
        }

    # 5. Première génération effective par l'IA.
    script_version = await workflow_orchestrator.generate_script(db, project_id)

    if not script_version:
        raise HTTPException(status_code=400, detail="Échec de la génération. Veuillez vérifier les documents sources.")

    return {
        "status": "success",
        "script_id": script_version.id,
        "version": script_version.version
    }


class ExtractTermsRequest(BaseModel):
    category: str = "LOGICIEL"
    platform: str = "TIKTOK"

class SaveTermsRequest(BaseModel):
    category: str = "LOGICIEL"
    terms: dict

@router.post("/{project_id}/extract-terms")
async def extract_project_terms(
    project_id: str,
    req: ExtractTermsRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    project = db.query(project_model.Project).filter(
        project_model.Project.id == project_id,
        project_model.Project.user_id == current_user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Projet non trouvé")

    from app.models.source_document import SourceDocument
    source_docs = db.query(SourceDocument).filter(SourceDocument.project_id == project_id).all()
    combined_text = await workflow_orchestrator._collect_source_text(source_docs)

    from app.services.source_analyzer import source_analyzer
    result = await source_analyzer.analyze_sources(combined_text, req.category, req.platform)
    return result

@router.post("/{project_id}/save-terms")
def save_project_terms(
    project_id: str,
    req: SaveTermsRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    project = db.query(project_model.Project).filter(
        project_model.Project.id == project_id,
        project_model.Project.user_id == current_user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Projet non trouvé")

    gen_params = db.query(GenerationParams).filter(GenerationParams.project_id == project_id).first()
    if not gen_params:
        gen_params = GenerationParams(
            project_id=project_id,
            format="PORTRAIT_HD",
            duration_target_sec=15,
            category=req.category,
            extracted_terms=req.terms
        )
        db.add(gen_params)
    else:
        gen_params.category = req.category
        gen_params.extracted_terms = req.terms

    db.commit()
    return {"status": "success", "category": req.category, "terms": req.terms}


@router.post("/{project_id}/linkedin-message", status_code=202)
async def launch_linkedin_message(
    project_id: str,
    req: LinkedInMessageRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Crée une ligne Pipeline V2 manuelle et lance le message LinkedIn."""
    project = db.query(project_model.Project).filter(
        project_model.Project.id == project_id,
        project_model.Project.user_id == current_user.id,
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Projet non trouvé")
    if project.publication_type != project_model.PublicationType.MESSAGE_LINKEDIN:
        raise HTTPException(
            status_code=400,
            detail="Le projet n'est pas configuré pour un message LinkedIn",
        )

    terms = {**req.terms}
    def term(*names: str) -> str:
        return next((str(terms[name]).strip() for name in names if str(terms.get(name, "")).strip()), "")

    # Le fichier en mémoire réutilise exactement le validateur et l'orchestrateur
    # Pipeline V2, afin que le workflow manuel ait les mêmes garanties que Excel.
    values = {
        # Identifiant stable : un remount ou un retour arrière ne doit pas
        # fabriquer une nouvelle publication pour le même projet.
        "id_video": f"manual-linkedin-{project_id}",
        "type_contenu": term("type_contenu", "categorie_produit") or "logiciel",
        "type_publication": "message_linkedin",
        "plateforme_cible": "LinkedIn",
        "duree_souhaitee": 0,
        "nom_produit": term("nom_produit", "nom_produit_service") or project.name,
        "probleme_resolu": term("probleme_resolu", "probleme"),
        "solution_proposee": term("solution_proposee", "solution"),
        "benefice_principal": term("benefice_principal", "benefice"),
        "appel_action": term("appel_action", "cta"),
        "date_publication": _to_naive_app_datetime(req.date_publication),
        "ton_souhaite": req.ton_souhaite,
        "longueur_message": req.longueur_message,
        "project_id": project_id,
        "script_version_id": req.script_version_id,
    }
    for key in ("preuve_chiffree", "temoignage_client", "argument_differenciant", "nom_entreprise", "mission"):
        if term(key):
            values[key] = term(key)

    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.append(list(values.keys()))
    sheet.append(list(values.values()))
    stream = io.BytesIO()
    workbook.save(stream)

    try:
        batch_id = await PipelineOrchestrator().run_batch(
            file_bytes=stream.getvalue(),
            filename="linkedin-message-manual.xlsx",
            user_id=current_user.id,
            db=db,
            script_version_id=req.script_version_id,
            force=req.force,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    from app.models.pipeline import PipelineRow
    pipeline_row = db.query(PipelineRow).filter(PipelineRow.batch_id == batch_id).first()
    return {"batch_id": batch_id, "row_id": pipeline_row.id if pipeline_row else None}
