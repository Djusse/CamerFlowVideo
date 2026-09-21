"""
Schémas Pydantic pour les paramètres de génération vidéo.
Validation des données d'entrée pour la création et mise à jour.
Définit le format, durée, style et objectif de la vidéo.
"""

from pydantic import BaseModel
from typing import Optional, List
from app.models.enums import VideoFormat

class GenerationParamsBase(BaseModel):
    format: VideoFormat
    duration_target_sec: int
    editorial_style: Optional[str] = None
    objective: Optional[str] = None
    category: Optional[str] = None

class GenerationParamsCreate(GenerationParamsBase):
    project_id: str

class GenerationParamsUpdate(BaseModel):
    format: Optional[VideoFormat] = None
    duration_target_sec: Optional[int] = None
    editorial_style: Optional[str] = None
    objective: Optional[str] = None
    category: Optional[str] = None

class GenerationParamsResponse(GenerationParamsBase):
    id: str
    project_id: str

    class Config:
        from_attributes = True
