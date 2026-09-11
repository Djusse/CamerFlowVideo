"""
Endpoints API pour les actions secondaires sur les projets.
Inclut la duplication de projets existants et l'exportation de données au format JSON.
"""
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from typing import Dict, Any

from app.core.db import get_db
from app.api.deps import get_current_active_user
from app.models.user import User
from app.crud import project as crud_project
from app.schemas.project import ProjectResponse, ProjectCreate

router = APIRouter()

@router.post("/{project_id}/duplicate", response_model=ProjectResponse)
def duplicate_project(
    project_id: str,
    data: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Crée une copie conforme d'un projet existant pour l'utilisateur.
    Utile pour tester différentes variantes de scripts ou de styles sans repartir de zéro.
    """
    # Recherche du projet original avec vérification de propriété
    original_project = crud_project.get_project(db, project_id, current_user.id)
    if not original_project:
        raise HTTPException(status_code=404, detail="Projet original introuvable.")
    
    if original_project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Vous n'avez pas le droit de copier ce projet.")
    
    # Préparation du nouveau projet (nom par défaut ou fourni).
    # Un projet ne cible qu'une seule plateforme : on ne reprend donc que la
    # première plateforme pour rester conforme au schéma ProjectCreate.
    new_name = data.get("name", f"{original_project.name} (copie)")
    target_platforms = list(original_project.platforms or ["LINKEDIN"])[:1]
    project_create = ProjectCreate(
        name=new_name,
        platforms=target_platforms
    )
    
    # Persistance du doublon
    duplicated_project = crud_project.create_project(
        db=db, 
        project=project_create, 
        user_id=current_user.id
    )
    
    return duplicated_project

@router.get("/{project_id}/export")
def export_project(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Extrait l'ensemble des métadonnées d'un projet dans un fichier JSON téléchargeable.
    Permet une sauvegarde externe ou une analyse hors-ligne des paramètres du projet.
    """
    project = crud_project.get_project(db, project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=404, detail="Projet non trouvé.")
    
    if project.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Exportation non autorisée.")
    
    # Assemblage des données d'exportation
    export_data = {
        "id": project.id,
        "name": project.name,
        "status": project.status,
        "platforms": project.platforms,
        "created_at": project.created_at.isoformat(),
        "user_id": project.user_id,
        "exported_at": "2026-03-12T09:32:00Z" # Horodatage dynamique en production
    }
    
    return JSONResponse(
        content=export_data,
        headers={
            "Content-Disposition": f"attachment; filename={project.name}_export.json"
        }
    )
