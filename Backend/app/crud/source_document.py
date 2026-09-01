"""
Opérations CRUD pour la gestion des documents sources.
Gère les textes, fichiers ou liens utilisés comme base pour la génération de scripts.
"""
from sqlalchemy.orm import Session
from typing import List, Optional
from app.models.source_document import SourceDocument
from app.schemas.source_document import SourceDocumentCreate, SourceDocumentUpdate

def get_source_document(db: Session, document_id: str) -> Optional[SourceDocument]:
    """Récupère un document source par son identifiant unique."""
    return db.query(SourceDocument).filter(SourceDocument.id == document_id).first()

def get_source_documents_by_project(db: Session, project_id: str, skip: int = 0, limit: int = 100) -> List[SourceDocument]:
    """Liste tous les documents sources associés à un projet spécifique."""
    return db.query(SourceDocument).filter(SourceDocument.project_id == project_id).offset(skip).limit(limit).all()

def create_source_document(db: Session, document: SourceDocumentCreate) -> SourceDocument:
    """Enregistre un nouveau document source (texte brut, PDF, lien URL, etc.)."""
    db_document = SourceDocument(**document.dict())
    db.add(db_document)
    db.commit()
    db.refresh(db_document)
    return db_document

def update_source_document(db: Session, document_id: str, document_update: SourceDocumentUpdate) -> Optional[SourceDocument]:
    """Met à jour les informations ou le contenu d'un document source."""
    db_document = get_source_document(db, document_id)
    if db_document:
        update_data = document_update.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_document, field, value)
        db.commit()
        db.refresh(db_document)
    return db_document

def delete_source_document(db: Session, document_id: str) -> bool:
    """Supprime un document source de la base de données."""
    db_document = get_source_document(db, document_id)
    if db_document:
        db.delete(db_document)
        db.commit()
        return True
    return False
