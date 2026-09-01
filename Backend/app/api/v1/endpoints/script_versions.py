"""
Endpoints API pour la gestion de l'historique et des versions de scripts.
Permet de consulter toutes les itérations générées par l'IA, de les modifier manuellement
et de valider la version finale qui servira au rendu vidéo.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, aliased
from typing import List

from app.core.db import get_db
from app.api.deps import get_current_user
from app.models.user import User as UserModel
from app.models.project import Project
from app.models.generation_params import GenerationParams
from app.models.script_version import ScriptVersion
from app.crud.script_version import (
    create_script_version, get_script_version, get_script_versions_by_project,
    get_latest_script_version, get_validated_script_versions, update_script_version,
    validate_script_version, delete_script_version
)
from app.crud.project import get_project
from app.schemas.script_version import ScriptVersionCreate, ScriptVersionResponse, ScriptVersionUpdate, ScriptHistoryItem

router = APIRouter()

@router.get("/history", response_model=List[ScriptHistoryItem])
def get_script_history(
    project_id: str = None,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    """
    Récupère une vue d'ensemble de tous les scripts générés pour l'utilisateur actuel.
    Joint les données du projet et des paramètres de génération pour enrichir l'affichage.
    """
    # Construction de la requête principale avec jointures pour les métadonnées
    query = (
        db.query(ScriptVersion, Project, GenerationParams, UserModel)
        .join(Project, ScriptVersion.project_id == Project.id)
        .outerjoin(GenerationParams, Project.id == GenerationParams.project_id)
        .join(UserModel, Project.user_id == UserModel.id)
        .filter(Project.user_id == current_user.id)
    )

    if project_id:
        query = query.filter(Project.id == project_id)

    # Tri par date de création (plus récent d'abord)
    results = query.order_by(ScriptVersion.created_at.desc()).offset(skip).limit(limit).all()
    
    history = []
    for sv, proj, gen_params, user in results:
        # --- Détermination du statut métier du script ---
        status = "review" # En attente de relecture par défaut
        if sv.is_validated:
            status = "validated" # Prêt pour la vidéo
        elif proj.status and str(proj.status) == "DRAFT":
            status = "draft" # Brouillon
        
        # --- Détermination du label descriptif du projet ---
        project_type = "Projet Vidéo"
        if gen_params and gen_params.objective:
             project_type = gen_params.objective
        elif proj.platforms:
             if isinstance(proj.platforms, list):
                  platforms = [p.capitalize() for p in proj.platforms]
                  project_type = ", ".join(platforms)
             else:
                  project_type = str(proj.platforms)

        history.append(ScriptHistoryItem(
            id=sv.id,
            project_id=proj.id,
            project_name=proj.name,
            project_type=project_type or "Général",
            version=sv.version,
            status=status,
            updated_at=sv.created_at,
            author_name=user.name if user.name else user.email
        ))
    
    return history

@router.post("/", response_model=ScriptVersionResponse)
def create_script_version_endpoint(
    script: ScriptVersionCreate,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    """
    Crée manuellement une nouvelle version de script pour un projet.
    """
    project = get_project(db, script.project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=404, detail="Projet non trouvé.")
    
    return create_script_version(db, script)

@router.get("/", response_model=List[ScriptVersionResponse])
def get_script_versions(
    project_id: str,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    """
    Liste toutes les versions de scripts associées à un projet particulier.
    Permet de suivre les évolutions du script au fil des itérations IA/Humain.
    """
    project = get_project(db, project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=404, detail="Accès au projet refusé.")
    
    return get_script_versions_by_project(db, project_id, skip=skip, limit=limit)

@router.get("/latest", response_model=ScriptVersionResponse)
def get_latest_script_version_endpoint(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    """
    Récupère la toute dernière itération du script générée pour ce projet.
    """
    project = get_project(db, project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=404, detail="Projet inconnu.")
    
    script = get_latest_script_version(db, project_id)
    if not script:
        raise HTTPException(status_code=404, detail="Aucun script n'a encore été généré.")
    
    return script

@router.get("/validated", response_model=List[ScriptVersionResponse])
def get_validated_script_versions_endpoint(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    """
    Filtre les scripts pour ne retourner que ceux qui ont été validés par l'utilisateur.
    """
    project = get_project(db, project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=404, detail="Projet introuvable.")
    
    return get_validated_script_versions(db, project_id)

@router.get("/{version_id}", response_model=ScriptVersionResponse)
def get_script_version_endpoint(
    version_id: str,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    """
    Consulte le contenu détaillé d'une version spécifique de script.
    """
    script = get_script_version(db, version_id)
    if not script:
        raise HTTPException(status_code=404, detail="Fiche script non trouvée.")
    
    project = get_project(db, script.project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=403, detail="Opération non autorisée.")
    
    return script

@router.put("/{version_id}", response_model=ScriptVersionResponse)
def update_script_version_endpoint(
    version_id: str,
    script_update: ScriptVersionUpdate,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    """
    Autorise l'édition du texte et du contenu d'une version de script.
    Base indispensable pour la personnalisation humaine après la génération IA.
    """
    script = get_script_version(db, version_id)
    if not script:
        raise HTTPException(status_code=404, detail="Script absent.")
    
    project = get_project(db, script.project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=403, detail="Permission refusée.")
    
    return update_script_version(db, version_id, script_update)

@router.post("/{version_id}/validate", response_model=ScriptVersionResponse)
def validate_script_version_endpoint(
    version_id: str,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    """
    Marque une version de script comme étant la version finale.
    Cette action débloque l'étape suivante du workflow : le rendu vidéo.
    """
    script = get_script_version(db, version_id)
    if not script:
        raise HTTPException(status_code=404, detail="Script introuvable.")
    
    project = get_project(db, script.project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=403, detail="Interdit.")
    
    # 1. Validation de l'entrée en DB
    validated_script = validate_script_version(db, version_id)
    
    # 2. Mise à jour de l'état global du projet pour informer le frontend
    project.status = "SCRIPT_VALIDATED"
    db.commit()
    db.refresh(project)
    
    return validated_script

@router.delete("/{version_id}")
def delete_script_version_endpoint(
    version_id: str,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    """
    Supprime définitivement une itération de script.
    """
    script = get_script_version(db, version_id)
    if not script:
        raise HTTPException(status_code=404, detail="Ressource absente.")
    
    project = get_project(db, script.project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=403, detail="Non autorisé.")
    
    success = delete_script_version(db, version_id)
    if not success:
        raise HTTPException(status_code=500, detail="Échec technique de la suppression.")
    
    return {"message": "Version du script supprimée."}

@router.post("/{version_id}/duplicate", response_model=ScriptVersionResponse)
def duplicate_script_version_endpoint(
    version_id: str,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    """
    Clone une version de script pour créer une nouvelle base de travail (nouvelle version).
    Permet de tester des modifications sans perdre l'original.
    """
    source_script = get_script_version(db, version_id)
    if not source_script:
        raise HTTPException(status_code=404, detail="Script source introuvable.")
    
    project = get_project(db, source_script.project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=403, detail="Accès refusé.")

    # Détermination du numéro de la prochaine version
    latest_script = get_latest_script_version(db, source_script.project_id)
    next_version = (latest_script.version + 1) if latest_script else 1

    # Création de la nouvelle entrée par clonage de contenu
    new_script_data = ScriptVersionCreate(
        project_id=source_script.project_id,
        version=next_version,
        content=source_script.content,
        is_validated=False 
    )
    
    return create_script_version(db, new_script_data)
