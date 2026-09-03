"""
Modèle SQLAlchemy pour les paramètres de génération vidéo.
Stocke les préférences de format, durée, style éditorial et objectif pour chaque projet.
Relation 1-1 avec Project via project_id.
"""

import uuid
from sqlalchemy import Column, String, ForeignKey, Enum as SqEnum, Integer, JSON
from sqlalchemy.orm import relationship
from app.models.base import Base
from app.models.enums import VideoFormat

class GenerationParams(Base):
    """
    Modèle stockant les préférences et réglages de génération vidéo pour un projet.
    Définit le ton, le format, l'objectif et la durée souhaitée.
    """
    __tablename__ = "generation_params"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Format de sortie (ex: PORTRAIT_HD, LANDSCAPE_FHD)
    format = Column(SqEnum(VideoFormat), nullable=False)
    
    # Paramètres de contenu
    duration_target_sec = Column(Integer, nullable=False) # Durée visée en secondes
    editorial_style = Column(String(500), nullable=True)   # Style (ex: informatif, humoristique)
    objective = Column(String(500), nullable=True)         # Objectif (ex: notoriété, vente)
    category = Column(String(100), nullable=True, default="LOGICIEL") # LOGICIEL, FORMATION, SERVICE, PRODUIT
    extracted_terms = Column(JSON, nullable=True)          # Grille des termes obligatoires et optionnels validés
    
    # Clé étrangère vers le projet (Liaison 1-1)
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=False, unique=True)
    
    # Relation bidirectionnelle avec le Projet
    project = relationship("Project", back_populates="generation_params")

    def __repr__(self):
        return f"<GenerationParams(id={self.id}, format={self.format}, duration={self.duration_target_sec})>"
