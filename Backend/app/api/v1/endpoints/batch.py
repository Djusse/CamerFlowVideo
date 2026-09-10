"""
Module d'aperçu de fichier Excel.

Permet d'uploader un fichier Excel et d'en extraire un aperçu structuré
avant tout traitement. La génération effective des vidéos est assurée par
le Pipeline V2 (voir app.api.v1.endpoints.pipeline).
"""
from fastapi import APIRouter, UploadFile, File, Depends
from typing import List, Optional
from pydantic import BaseModel
import os
import logging

logger = logging.getLogger(__name__)

from app.api.deps import get_current_user
from app.models.user import User as UserModel
from app.services.excel_batch_service import parse_excel_file

router = APIRouter()

# ─── Schémas de données Pydantic ─────────────────────────────────────────────

class ExcelRowPreview(BaseModel):
    """Représentation simplifiée d'une ligne Excel pour l'aperçu utilisateur."""
    row_number: int
    titre: str
    script: str
    date_publication: Optional[str]
    heure_publication: Optional[str] = None
    plateforme: str
    format: str
    warnings: List[str]

class ExcelPreviewResponse(BaseModel):
    """Résultat de l'analyse initiale du fichier Excel."""
    rows: List[ExcelRowPreview]
    errors: List[str]
    warnings: List[str]
    total_rows: int
    valid_rows: int

# ─── Endpoints ───────────────────────────────────────────────────────────────

@router.post("/excel-upload", response_model=ExcelPreviewResponse)
async def excel_upload_preview(
    file: UploadFile = File(...),
    current_user: UserModel = Depends(get_current_user),
):
    """
    Analyse un fichier Excel et retourne un aperçu structuré de son contenu.
    Aucune donnée n'est créée en base de données à cette étape.
    Cela permet à l'utilisateur de valider le format et de voir les éventuels 'warnings'.
    """
    content = await file.read()

    # Stockage temporaire pour debug si nécessaire
    temp_dir = "/tmp"
    if not os.path.exists(temp_dir):
        os.makedirs(temp_dir)
    with open(os.path.join(temp_dir, "last_upload.xlsx"), "wb") as f_out:
        f_out.write(content)

    # Analyse via le service dédié
    result = parse_excel_file(content, filename=file.filename or "")

    return ExcelPreviewResponse(
        rows=[
            ExcelRowPreview(
                row_number=r.row_number,
                titre=r.titre,
                script=r.script,
                date_publication=r.date_publication,
                heure_publication=r.heure_publication,
                plateforme=r.plateforme,
                format=r.format,
                warnings=r.warnings,
            )
            for r in result.rows
        ],
        errors=result.errors,
        warnings=result.warnings,
        total_rows=result.total_rows,
        valid_rows=result.valid_rows,
    )
