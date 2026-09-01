"""
Opérations CRUD pour la gestion des paramètres de génération vidéo.
Permet de manipuler les réglages tels que la voix, le style éditorial, la durée, etc.
"""
from sqlalchemy.orm import Session
from typing import Optional
from app.models.generation_params import GenerationParams
from app.schemas.generation_params import GenerationParamsCreate, GenerationParamsUpdate

def get_generation_params(db: Session, params_id: str) -> Optional[GenerationParams]:
    """Récupère un jeu de paramètres spécifique par son identifiant unique."""
    return db.query(GenerationParams).filter(GenerationParams.id == params_id).first()

def get_generation_params_by_project(db: Session, project_id: str) -> Optional[GenerationParams]:
    """Extrait les paramètres de génération liés à un projet précis."""
    return db.query(GenerationParams).filter(GenerationParams.project_id == project_id).first()

def create_generation_params(db: Session, params: GenerationParamsCreate) -> GenerationParams:
    """Initialise et enregistre de nouveaux paramètres de génération en base de données."""
    db_params = GenerationParams(**params.dict())
    db.add(db_params)
    db.commit()
    db.refresh(db_params)
    return db_params

def update_generation_params(db: Session, params_id: str, params_update: GenerationParamsUpdate) -> Optional[GenerationParams]:
    """
    Modifie les paramètres existants. 
    Seuls les champs fournis dans la requête de mise à jour sont impactés.
    """
    db_params = get_generation_params(db, params_id)
    if db_params:
        update_data = params_update.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_params, field, value)
        db.commit()
        db.refresh(db_params)
    return db_params

def delete_generation_params(db: Session, params_id: str) -> bool:
    """Supprime définitivement un enregistrement de paramètres."""
    db_params = get_generation_params(db, params_id)
    if db_params:
        db.delete(db_params)
        db.commit()
        return True
    return False
