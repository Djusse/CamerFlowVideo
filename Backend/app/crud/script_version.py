"""
Opérations CRUD pour la gestion des versions de scripts (scénarios).
Permet de conserver l'historique des itérations générées par l'IA ou modifiées par l'utilisateur.
"""
from sqlalchemy.orm import Session
from typing import List, Optional
from app.models.script_version import ScriptVersion
from app.schemas.script_version import ScriptVersionCreate, ScriptVersionUpdate

def get_script_version(db: Session, version_id: str) -> Optional[ScriptVersion]:
    """Récupère une version de script spécifique via son identifiant unique."""
    return db.query(ScriptVersion).filter(ScriptVersion.id == version_id).first()

def get_script_versions_by_project(db: Session, project_id: str, skip: int = 0, limit: int = 100) -> List[ScriptVersion]:
    """Liste toutes les versions de scripts produites pour un projet donné."""
    return db.query(ScriptVersion).filter(ScriptVersion.project_id == project_id).offset(skip).limit(limit).all()

def get_latest_script_version(db: Session, project_id: str) -> Optional[ScriptVersion]:
    """Extrait la version la plus récente du script d'un projet pour la génération ou l'édition."""
    return db.query(ScriptVersion).filter(ScriptVersion.project_id == project_id).order_by(ScriptVersion.version.desc()).first()

def get_validated_script_versions(db: Session, project_id: str) -> List[ScriptVersion]:
    """Récupère uniquement les scripts ayant reçu une validation (is_validated=True)."""
    return db.query(ScriptVersion).filter(
        ScriptVersion.project_id == project_id,
        ScriptVersion.is_validated == True
    ).order_by(ScriptVersion.version.desc()).all()

def create_script_version(db: Session, script: ScriptVersionCreate) -> ScriptVersion:
    """Crée et enregistre une nouvelle itération de script en base."""
    db_script = ScriptVersion(**script.dict())
    db.add(db_script)
    db.commit()
    db.refresh(db_script)
    return db_script

def update_script_version(db: Session, version_id: str, script_update: ScriptVersionUpdate) -> Optional[ScriptVersion]:
    """Met à jour le contenu ou les métadonnées d'une version de script existante."""
    db_script = get_script_version(db, version_id)
    if db_script:
        update_data = script_update.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_script, field, value)
        db.commit()
        db.refresh(db_script)
    return db_script

def validate_script_version(db: Session, version_id: str) -> Optional[ScriptVersion]:
    """Marque officiellement une version de script comme validée pour la production vidéo."""
    db_script = get_script_version(db, version_id)
    if db_script:
        db_script.is_validated = True
        db.commit()
        db.refresh(db_script)
    return db_script

def delete_script_version(db: Session, version_id: str) -> bool:
    """Supprime une version de script de la base de données."""
    db_script = get_script_version(db, version_id)
    if db_script:
        db.delete(db_script)
        db.commit()
        return True
    return False
