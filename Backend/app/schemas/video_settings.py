"""Schémas API des préférences vidéo générales."""

from typing import Literal

from pydantic import BaseModel


VideoQuality = Literal["test", "low", "medium", "high"]


class VideoSettingsUpdate(BaseModel):
    quality: VideoQuality


class VideoSettingsResponse(BaseModel):
    quality: VideoQuality

    class Config:
        from_attributes = True