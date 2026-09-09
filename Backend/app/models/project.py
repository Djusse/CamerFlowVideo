import uuid
from sqlalchemy import Column, String, DateTime, ForeignKey, Enum as SqEnum, JSON
from sqlalchemy.orm import relationship
from datetime import datetime
import enum
from app.models.base import Base

class WorkflowStatus(str, enum.Enum):
    """
    Énumération des différents états possibles d'un projet dans le workflow.
    """
    DRAFT = "DRAFT"                        # Projet en cours de création / brouillon
    SCRIPT_VALIDATED = "SCRIPT_VALIDATED"  # Script approuvé par l'utilisateur
    VIDEO_GENERATING = "VIDEO_GENERATING"  # Vidéo en cours de génération par l'IA
    VIDEO_READY = "VIDEO_READY"            # Vidéo prête pour le téléchargement ou la publication
    PUBLISHED = "PUBLISHED"                # Vidéo publiée sur au moins un réseau social
    FAILED = "FAILED"                      # Échec lors d'une étape du workflow

class PublicationType(str, enum.Enum):
    VIDEO = "video"
    MESSAGE_LINKEDIN = "message_linkedin"

class Project(Base):
    """
    Modèle SQLAlchemy représentant un projet vidéo.
    Chaque projet est lié à un utilisateur et contient l'ensemble des ressources
    associées (documents sources, scripts, vidéos).
    """
    __tablename__ = "projects"

    # UUID unique généré automatiquement pour chaque projet
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(255), nullable=False)
    status = Column(SqEnum(WorkflowStatus), default=WorkflowStatus.DRAFT, nullable=False)
    publication_type = Column(
        SqEnum(
            PublicationType,
            values_callable=lambda values: [item.value for item in values],
            name="publication_type",
        ),
        default=PublicationType.VIDEO,
        nullable=False,
    )
    # Liste des réseaux sociaux visés (ex: ["linkedin", "youtube", "tiktok"])
    platforms = Column(JSON, nullable=False) 
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Lien vers l'utilisateur propriétaire du projet
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    
    # Relations avec les autres modèles (One-to-Many ou One-to-One)
    owner = relationship("User", back_populates="projects")
    source_documents = relationship("SourceDocument", back_populates="project", cascade="all, delete-orphan")
    generation_params = relationship("GenerationParams", back_populates="project", uselist=False, cascade="all, delete-orphan")
    script_versions = relationship("ScriptVersion", back_populates="project", cascade="all, delete-orphan")
    video_versions = relationship("VideoVersion", back_populates="project", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Project(id={self.id}, name={self.name}, status={self.status})>"
