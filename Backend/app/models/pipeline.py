"""
Modèles SQLAlchemy pour le Pipeline V2.

PipelineBatch  : représente un lot (batch) de publications issu d'un fichier Excel.
PipelineRow    : représente le traitement d'une ligne individuelle du batch.
PipelineStatus : énumération des états possibles d'une ligne de pipeline.
"""

import uuid
import enum
from datetime import datetime

from sqlalchemy import Boolean, Column, String, Integer, DateTime, Text, JSON, ForeignKey, Enum as SqEnum
from sqlalchemy.orm import relationship

from app.models.base import Base


class PipelineStatus(str, enum.Enum):
    """États du cycle de vie d'une ligne de pipeline."""
    REVIEW_PENDING = "REVIEW_PENDING"  # Contenu généré, lecture/validation utilisateur requise
    REVIEWED   = "REVIEWED"   # Contenu lu et validé par l'utilisateur
    PENDING    = "PENDING"     # En attente de traitement
    SCHEDULED  = "SCHEDULED"   # Planifiée pour une date future (date_publication)
    ROUTING    = "ROUTING"     # Sélection et injection du template prompt
    GENERATING = "GENERATING"  # Génération du texte via LLM
    TTS        = "TTS"         # Synthèse vocale edge-tts
    SRT        = "SRT"         # Génération des sous-titres
    COMPOSING  = "COMPOSING"   # Composition vidéo MoviePy
    PUBLISHING = "PUBLISHING"  # Publication sur la plateforme cible
    PUBLISHED  = "PUBLISHED"   # Publiée avec succès
    FAILED     = "FAILED"      # Échec à une étape du pipeline


class PipelineBatch(Base):
    """
    Lot de publications déclenché depuis un fichier Excel.
    Un batch regroupe toutes les PipelineRow issues du même upload.
    """
    __tablename__ = "pipeline_batches"

    id         = Column(String(36),  primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id    = Column(String(36),  ForeignKey("users.id"), nullable=False)
    filename   = Column(String(255),  nullable=True)
    total_rows = Column(Integer,     default=0)
    # Contexte figé au lancement : il ne doit pas changer si les paramètres
    # utilisateur sont modifiés pendant l'exécution d'un batch.
    publication_mode = Column(String(20), default="SIMULATION", nullable=False)
    real_publication_confirmed = Column(Boolean, default=False, nullable=False)
    source     = Column(String(40), default="excel_direct", nullable=False)
    # REVIEW_PENDING | READY | RUNNING | COMPLETED | FAILED
    status     = Column(String(20),  default="RUNNING", nullable=False)
    created_at = Column(DateTime,    default=datetime.utcnow)
    updated_at = Column(DateTime,    default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relations
    user = relationship("User")
    rows = relationship("PipelineRow", back_populates="batch", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<PipelineBatch(id={self.id}, filename={self.filename}, status={self.status})>"


class PipelineRow(Base):
    """
    Ligne individuelle d'un PipelineBatch.
    Stocke l'état courant, les logs structurés et le résultat de la publication.
    """
    __tablename__ = "pipeline_rows"

    id               = Column(String(36),   primary_key=True, default=lambda: str(uuid.uuid4()))
    batch_id         = Column(String(36),   ForeignKey("pipeline_batches.id"), nullable=False, index=True)
    user_id          = Column(String(36),   ForeignKey("users.id"), nullable=False)
    project_id       = Column(String(36),   ForeignKey("projects.id"), nullable=True)  # Lien vers le projet créé
    row_number       = Column(Integer,      nullable=False)
    id_video         = Column(String(255),  nullable=True)
    type_publication = Column(String(30),   nullable=False)
    plateforme_cible = Column(String(30),   nullable=False)
    status           = Column(SqEnum(PipelineStatus), default=PipelineStatus.PENDING, nullable=False)
    current_step     = Column(String(50),   nullable=True)
    reviewed_by      = Column(String(36),   ForeignKey("users.id"), nullable=True)
    reviewed_at      = Column(DateTime,     nullable=True)
    error_message    = Column(Text,         nullable=True)
    script           = Column(Text,         nullable=True)  # Script généré par l'IA
    caption          = Column(Text,         nullable=True)  # Légende/caption générée
    video_url        = Column(String(1024), nullable=True)  # URL de la vidéo stockée localement
    published_url    = Column(String(1024), nullable=True)  # URL externe sur la plateforme sociale
    date_publication = Column(DateTime,     nullable=False, default=datetime.utcnow)
    excel_snapshot   = Column(JSON,         nullable=True)   # copie ExcelRowV2 pour exécution différée
    log_data         = Column(JSON,         nullable=True)   # logs structurés par étape
    created_at       = Column(DateTime,     default=datetime.utcnow)
    updated_at       = Column(DateTime,     default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relations : préciser les clés étrangères car user_id et reviewed_by
    # référencent tous deux la table users.
    user = relationship("User", foreign_keys=[user_id])
    reviewer = relationship("User", foreign_keys=[reviewed_by])
    batch = relationship("PipelineBatch", back_populates="rows")

    def __repr__(self):
        return (
            f"<PipelineRow(id={self.id}, batch_id={self.batch_id}, "
            f"row_number={self.row_number}, status={self.status})>"
        )
