"""
Endpoints API pour la gestion des documents sources (PDF, DOCX, PPTX).
Ces fichiers servent de base de connaissances à l'IA pour générer les scripts vidéo.
Gère l'upload vers le stockage objet (MinIO/S3) et le référencement en base de données.
"""
from fastapi import APIRouter, Depends, HTTPException, status, File, UploadFile, Form
from sqlalchemy.orm import Session
from typing import List
import io
import os
import logging

from app.core.db import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.enums import SourceType
from app.core.minio_client import minio_client, MINIO_BUCKET, get_presigned_url
from app.crud.source_document import (
    create_source_document, get_source_document, get_source_documents_by_project,
    update_source_document, delete_source_document
)
from app.crud.project import get_project
from app.schemas.source_document import SourceDocumentCreate, SourceDocumentResponse, SourceDocumentUpdate

logger = logging.getLogger(__name__)
router = APIRouter()

@router.post("/upload", response_model=SourceDocumentResponse)
async def upload_source_document_endpoint(
    project_id: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Téléversement physique d'un document source.
    Le fichier est stocké sur MinIO et ses métadonnées sont enregistrées en DB.
    """
    logger.info(f"Upload source document - project_id: {project_id}, user_id: {current_user.id}, filename: {file.filename}")
    
    # 1. Validation de l'accès au projet
    project = get_project(db, project_id, current_user.id)
    if not project:
        logger.warning(f"Projet inaccessible - project_id: {project_id}, user_id: {current_user.id}")
        raise HTTPException(status_code=404, detail="Projet inaccessible.")

    # 2. Lecture et analyse du fichier
    content = await file.read()
    file_size = len(content)
    
    # Détection automatique du type de document selon l'extension
    ext = file.filename.split('.')[-1].upper()
    source_type = SourceType.PDF
    if ext == 'DOCX': source_type = SourceType.DOCX
    elif ext == 'PPTX': source_type = SourceType.PPTX
    
    # Sauvegarde locale systématique (backup local)
    local_dir = os.path.join("uploads", "projects", project_id, "sources")
    os.makedirs(local_dir, exist_ok=True)
    local_file_path = os.path.join(local_dir, file.filename)
    with open(local_file_path, "wb") as f:
        f.write(content)

    # 3. Transfert vers le stockage objet (MinIO)
    try:
        if not minio_client.bucket_exists(MINIO_BUCKET):
            minio_client.make_bucket(MINIO_BUCKET)
        
        # Organisation du stockage par projet
        object_name = f"projects/{project_id}/sources/{file.filename}"
        minio_client.put_object(
            MINIO_BUCKET,
            object_name,
            data=io.BytesIO(content),
            length=file_size,
            content_type=file.content_type or "application/octet-stream"
        )
        url = get_presigned_url(MINIO_BUCKET, object_name)
    except Exception as e:
        logger.error(f"Erreur lors de l'upload MinIO : {e}")
        # Fallback local
        url = f"local://{local_file_path}"

    # 4. Création de l'entrée en base de données
    doc_create = SourceDocumentCreate(
        type=source_type,
        filename=file.filename,
        url=url,
        project_id=project_id
    )
    
    return create_source_document(db, doc_create)

@router.post("/", response_model=SourceDocumentResponse)
def create_source_document_endpoint(
    document: SourceDocumentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Enregistre un document source déjà stocké ailleurs (par URL).
    """
    project = get_project(db, document.project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=404, detail="Projet introuvable.")
    
    return create_source_document(db, document)

@router.get("/", response_model=List[SourceDocumentResponse])
def get_source_documents(
    project_id: str,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Liste tous les documents de référence ajoutés à un projet.
    """
    project = get_project(db, project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=404, detail="Accès au projet refusé.")
    
    return get_source_documents_by_project(db, project_id, skip=skip, limit=limit)

@router.get("/{document_id}", response_model=SourceDocumentResponse)
def get_source_document_endpoint(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Consulte les métadonnées d'un document source spécifique.
    """
    document = get_source_document(db, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document non trouvé.")
    
    project = get_project(db, document.project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=403, detail="Permission insuffisante.")
    
    return document

@router.put("/{document_id}", response_model=SourceDocumentResponse)
def update_source_document_endpoint(
    document_id: str,
    document_update: SourceDocumentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Met à jour les informations (nom, type, URL) d'un document source.
    """
    document = get_source_document(db, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document absent.")
    
    project = get_project(db, document.project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=403, detail="Opération interdite.")
    
    return update_source_document(db, document_id, document_update)

@router.delete("/{document_id}")
def delete_source_document_endpoint(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Supprime un document source du projet. 
    Note : Le fichier physique dans MinIO devrait idéalement être supprimé aussi.
    """
    document = get_source_document(db, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document non trouvé.")
    
    project = get_project(db, document.project_id, current_user.id)
    if not project:
        raise HTTPException(status_code=403, detail="Accès refusé.")
    
    success = delete_source_document(db, document_id)
    if not success:
        raise HTTPException(status_code=500, detail="Erreur interne lors de la suppression.")
    
    return {"message": "Document source supprimé avec succès."}
