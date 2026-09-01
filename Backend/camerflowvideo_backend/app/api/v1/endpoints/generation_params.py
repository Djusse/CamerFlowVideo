from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.crud.generation_params import (
    create_generation_params, get_generation_params, get_generation_params_by_project,
    update_generation_params, delete_generation_params
)
from app.crud.project import get_project
from app.schemas.generation_params import GenerationParamsCreate, GenerationParamsResponse, GenerationParamsUpdate

router = APIRouter()

@router.post("/", response_model=GenerationParamsResponse)
def create_generation_params_endpoint(
    params: GenerationParamsCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Vérifier que l'utilisateur a accès au projet
    project = get_project(db, params.project_id, current_user.id)
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Projet non trouvé"
        )
    
    # Vérifier si des paramètres de génération existent déjà pour ce projet
    existing_params = get_generation_params_by_project(db, params.project_id)
    if existing_params:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Les paramètres de génération existent déjà pour ce projet"
        )
    
    return create_generation_params(db, params)

@router.get("/project/{project_id}", response_model=GenerationParamsResponse)
def get_generation_params_by_project_endpoint(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Vérifier que l'utilisateur a accès au projet
    project = get_project(db, project_id, current_user.id)
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Projet non trouvé"
        )
    
    params = get_generation_params_by_project(db, project_id)
    if not params:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Paramètres de génération non trouvés pour ce projet"
        )
    
    return params

@router.get("/{params_id}", response_model=GenerationParamsResponse)
def get_generation_params_endpoint(
    params_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    params = get_generation_params(db, params_id)
    if not params:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Paramètres de génération non trouvés"
        )
    
    # Vérifier que l'utilisateur a accès au projet
    project = get_project(db, params.project_id, current_user.id)
    if not project:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permissions insuffisantes"
        )
    
    return params

@router.put("/{params_id}", response_model=GenerationParamsResponse)
def update_generation_params_endpoint(
    params_id: str,
    params_update: GenerationParamsUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    params = get_generation_params(db, params_id)
    if not params:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Paramètres de génération non trouvés"
        )
    
    # Vérifier que l'utilisateur a accès au projet
    project = get_project(db, params.project_id, current_user.id)
    if not project:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permissions insuffisantes"
        )
    
    return update_generation_params(db, params_id, params_update)

@router.delete("/{params_id}")
def delete_generation_params_endpoint(
    params_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    params = get_generation_params(db, params_id)
    if not params:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Paramètres de génération non trouvés"
        )
    
    # Vérifier que l'utilisateur a accès au projet
    project = get_project(db, params.project_id, current_user.id)
    if not project:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permissions insuffisantes"
        )
    
    success = delete_generation_params(db, params_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Échec de la suppression des paramètres de génération"
        )
    
    return {"message": "Paramètres de génération supprimés avec succès"}
