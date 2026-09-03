"""
Schémas Pydantic pour les scènes de script vidéo.
Structure les données de narration et description visuelle.
Utilisé pour l'organisation du contenu en séquences.
"""

from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
import uuid

class Scene(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    index: int
    title: str
    narration: str
    visual_description: Optional[str] = ""
    updated_at: Optional[datetime] = None
    is_dirty: bool = False
