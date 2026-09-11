"""Préférences vidéo générales d'un utilisateur."""

import uuid

from sqlalchemy import Column, ForeignKey, String
from sqlalchemy.orm import relationship

from app.models.base import Base


class VideoSettings(Base):
    __tablename__ = "video_settings"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, unique=True)
    quality = Column(String(10), nullable=False, default="test", server_default="test")
    # Mode sécurisé par défaut : aucune API sociale n'est appelée en simulation.
    publication_mode = Column(
        String(20),
        nullable=False,
        default="SIMULATION",
        server_default="SIMULATION",
    )

    user = relationship("User", back_populates="video_settings")