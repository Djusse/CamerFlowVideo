"""
Schémas Pydantic pour les versions de scripts.
Gestion du cycle de vie des scripts avec validation.
Supporte l'historique et le suivi des modifications.
"""

from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class ScriptVersionBase(BaseModel):
    version: int
    content: str
    is_validated: bool = False

class ScriptVersionCreate(ScriptVersionBase):
    project_id: str

class ScriptVersionUpdate(BaseModel):
    content: Optional[str] = None
    is_validated: Optional[bool] = None

class ScriptVersionResponse(ScriptVersionBase):
    id: str
    project_id: str
    created_at: datetime

    class Config:
        from_attributes = True

class ScriptHistoryItem(BaseModel):
    id: str
    project_id: str
    project_name: str
    project_type: str
    version: int
    status: str
    updated_at: datetime
    author_name: str

    class Config:
        from_attributes = True
