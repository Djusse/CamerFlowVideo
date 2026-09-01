"""
Schémas Pydantic pour les versions vidéos.
Gestion complète du cycle de vie des vidéos.
Supporte les métadonnées, statuts et historique.
"""

from pydantic import BaseModel
from datetime import datetime
from typing import Optional
from app.models.enums import VideoStatus

class VideoVersionBase(BaseModel):
    version: int
    video_url: Optional[str] = None
    job_id: Optional[str] = None
    status: VideoStatus
    provider: Optional[str] = None
    metadata_json: Optional[dict] = None

class VideoVersionCreate(VideoVersionBase):
    project_id: str
    bucket_name: Optional[str] = "internal"
    file_size: Optional[int] = None
    content_type: Optional[str] = None
    data: Optional[bytes] = None

class VideoVersionUpdate(BaseModel):
    version: Optional[int] = None
    video_url: Optional[str] = None
    status: Optional[VideoStatus] = None
    bucket_name: Optional[str] = None
    file_size: Optional[int] = None
    content_type: Optional[str] = None

class VideoVersionResponse(VideoVersionBase):
    id: int
    uuid: str
    project_id: str
    bucket_name: Optional[str]
    file_size: Optional[int]
    content_type: Optional[str]
    created_at: datetime
    
    class Config:
        from_attributes = True

class VideoHistoryItem(BaseModel):
    id: int
    project_id: str
    project_name: str
    project_type: str
    version: int
    status: str
    duration: Optional[int] = 0
    format: Optional[str] = ""
    quality: Optional[str] = "Standard"
    updated_at: datetime
    author_name: str
