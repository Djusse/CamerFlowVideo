import uuid
from sqlalchemy import Column, String, ForeignKey, Enum as SqEnum, DateTime, Integer
from sqlalchemy.orm import relationship
from datetime import datetime
from app.models.base import Base
from app.models.enums import Platform, PublishStatus

class Publication(Base):
    """
    Modèle représentant une occurrence de publication sur un réseau social.
    Fait le lien entre une version de vidéo et le résultat final sur la plateforme.
    """
    __tablename__ = "publications"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Destination et Planification
    platform = Column(SqEnum(Platform), nullable=False) # Plateforme (ex: LINKEDIN)
    scheduled_at = Column(DateTime, nullable=True)     # Date/Heure de début de publication
    status = Column(SqEnum(PublishStatus), nullable=False) # Résultat (ex: SUCCESS, FAILED)
    
    # Référence externe fournie par l'API du réseau social (post ID)
    external_id = Column(String(255), nullable=True)
    
    # Liaison vers la ressource média publiée
    video_version_id = Column(Integer, ForeignKey("video_versions.id"), nullable=False)
    
    # Accès à la version vidéo parente
    video_version = relationship("VideoVersion", back_populates="publications")

    def __repr__(self):
        return f"<Publication(id={self.id}, platform={self.platform}, status={self.status})>"
