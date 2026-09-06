from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel

from app.core.db import get_db
from app.api.deps import get_current_active_user
from app.models.user import User
from app.schemas.project import ProjectCreate, ProjectResponse, ProjectUpdate, ProjectGenerationRequest, ProjectWithDetails
from app.crud import project as crud_project
from app.models.generation_params import GenerationParams
from app.models import project as project_model
from app.services.workflow_orchestrator import workflow_orchestrator

router = APIRouter()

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
        project.script = pipeline_row.script
    else:
        project.pipeline_row_id = None
        project.video_url = None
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

    # 2. Mise à jour des plateformes de destination cibles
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

    # 4. Appel asynchrone à l'orchestrateur de workflow pour la génération effective par l'IA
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
