"""
Schémas Pydantic pour les documents sources.
Validation des différents types de contenus d'entrée.
Supporte PDF, DOCX, URL et idées textuelles.
"""

from pydantic import BaseModel
from typing import Optional
from app.models.enums import SourceType

class SourceDocumentBase(BaseModel):
    type: SourceType
    filename: str
    url: str

class SourceDocumentCreate(SourceDocumentBase):
    project_id: str

class SourceDocumentUpdate(BaseModel):
    type: Optional[SourceType] = None
    filename: Optional[str] = None
    url: Optional[str] = None

class SourceDocumentResponse(SourceDocumentBase):
    id: str
    project_id: str

    class Config:
        from_attributes = True
