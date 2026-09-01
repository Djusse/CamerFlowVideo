"""
Schémas Pydantic pour les publications sur réseaux sociaux.
Gère les statuts de publication, planification et métriques.
Supporte les plateformes multiples (LinkedIn, TikTok, YouTube).
"""

from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
from app.models.enums import Platform, PublishStatus

class PublicationBase(BaseModel):
    platform: Platform
    scheduled_at: Optional[datetime] = None
    status: PublishStatus
    external_id: Optional[str] = None

class PublicationCreate(PublicationBase):
    video_version_id: int

class PublicationUpdate(BaseModel):
    scheduled_at: Optional[datetime] = None
    status: Optional[PublishStatus] = None
    external_id: Optional[str] = None

class PublicationResponse(PublicationBase):
    id: str
    video_version_id: int
    project_name: Optional[str] = None
    project_description: Optional[str] = None
    views: int = 0
    likes: int = 0

    class Config:
        from_attributes = True

class PublicationPaginatedResponse(BaseModel):
    items: List[PublicationResponse]
    total: int
    page: int
    limit: int
