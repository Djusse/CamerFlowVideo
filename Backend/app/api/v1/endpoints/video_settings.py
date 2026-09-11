"""API des préférences vidéo générales de l'utilisateur connecté."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.db import get_db
from app.models.user import User
from app.models.video_settings import VideoSettings
from app.schemas.video_settings import VideoSettingsResponse, VideoSettingsUpdate

router = APIRouter()


def _get_or_create(db: Session, user: User) -> VideoSettings:
    settings = db.query(VideoSettings).filter(VideoSettings.user_id == user.id).first()
    if settings is None:
        settings = VideoSettings(
            user_id=user.id,
            quality="test",
            publication_mode="SIMULATION",
        )
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


@router.get("/", response_model=VideoSettingsResponse)
def get_video_settings(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return _get_or_create(db, current_user)


@router.put("/", response_model=VideoSettingsResponse)
def update_video_settings(
    payload: VideoSettingsUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    settings = _get_or_create(db, current_user)
    settings.quality = payload.quality
    if payload.publication_mode is not None:
        settings.publication_mode = payload.publication_mode
    db.commit()
    db.refresh(settings)
    return settings