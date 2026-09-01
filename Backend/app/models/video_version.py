import uuid
from sqlalchemy import Column, Integer, String, DateTime, Text, LargeBinary, ForeignKey, JSON, Enum as SqEnum
from datetime import datetime
from sqlalchemy.orm import relationship
from app.models.base import Base
from app.models.enums import VideoStatus

class VideoVersion(Base):
    """
    Modèle représentant le résultat final d'une production vidéo.
    Contient les informations de stockage, le statut de génération et les métadonnées techniques.
    """
    __tablename__ = "video_versions"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    uuid = Column(String(36), unique=True, default=lambda: str(uuid.uuid4()))
    
    # Numérotation de la version et lien vers le fichier (si disponible)
    version = Column(Integer, nullable=False, default=1)
    video_url = Column(Text, nullable=True) 
    
    # Identifiant de tâche chez le fournisseur (ex: JobID JSON2Video)
    job_id = Column(String(100), nullable=True) 
    
    # État actuel (ex: GENERATING, READY, FAILED)
    status = Column(SqEnum(VideoStatus), default=VideoStatus.GENERATING, nullable=False)
    
    # Détails de stockage
    bucket_name = Column(String(100), nullable=False)
    file_size = Column(Integer, nullable=True)
    content_type = Column(String(100), nullable=True)
    
    # Données binaires du fichier vidéo (si stocké en base)
    data = Column(LargeBinary(length=4294967295), nullable=True)
    
    # Fournisseur utilisé et données de tracking additionnelles
    provider = Column(String(50), nullable=True) # sora, json2video, etc.
    metadata_json = Column(JSON, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Liaison au projet d'origine
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=False)
    
    # Relations avec les autres entités
    project = relationship("Project", back_populates="video_versions")
    publications = relationship("Publication", back_populates="video_version", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<VideoVersion(id={self.id}, uuid={self.uuid}, version={self.version}, status={self.status})>"
