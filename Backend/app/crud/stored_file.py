"""
Opérations CRUD pour la gestion des fichiers stockés directement en base de données (BLOB).
Principalement utilisé pour les logos de branding ou les fichiers temporaires.
"""
from sqlalchemy.orm import Session
from app.models.stored_file import StoredFile
from typing import Optional

def save_file(db: Session, object_name: str, data: bytes, content_type: str = "application/octet-stream") -> StoredFile:
    """
    Enregistre ou met à jour un fichier binaire. 
    Si le nom de l'objet existe déjà, le contenu est écrasé.
    """
    db_file = db.query(StoredFile).filter(StoredFile.object_name == object_name).first()
    if db_file:
        db_file.data = data
        db_file.content_type = content_type
    else:
        db_file = StoredFile(
            object_name=object_name,
            content_type=content_type,
            data=data
        )
        db.add(db_file)
    db.commit()
    db.refresh(db_file)
    return db_file

def get_file(db: Session, object_name: str) -> Optional[StoredFile]:
    """Récupère l'objet binaire et ses métadonnées par son nom unique."""
    return db.query(StoredFile).filter(StoredFile.object_name == object_name).first()

def delete_file(db: Session, object_name: str) -> bool:
    """Supprime un fichier stocké en base."""
    db_file = db.query(StoredFile).filter(StoredFile.object_name == object_name).first()
    if db_file:
        db.delete(db_file)
        db.commit()
        return True
    return False
