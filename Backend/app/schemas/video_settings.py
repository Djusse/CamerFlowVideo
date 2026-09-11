"""Schémas API des préférences vidéo générales."""

from typing import Literal

from pydantic import BaseModel


VideoQuality = Literal["test", "low", "medium", "high"]
PublicationMode = Literal["SIMULATION", "REAL_ALLOWED"]


class VideoSettingsUpdate(BaseModel):
    quality: VideoQuality
    publication_mode: PublicationMode | None = None


class VideoSettingsResponse(BaseModel):
    quality: VideoQuality
    publication_mode: PublicationMode

    class Config:
        from_attributes = True