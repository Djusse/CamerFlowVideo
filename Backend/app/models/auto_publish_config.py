"""
Modèle pour la configuration d'auto-publication Google Sheets.
Stocke les paramètres de traitement par utilisateur.
Suit la dernière ligne traitée et l'état actif/inactif.
Relation 1-1 avec User pour éviter les configurations multiples.
"""

import uuid
from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey, Integer
from sqlalchemy.orm import relationship
from datetime import datetime

from app.models.base import Base

class AutoPublishConfig(Base):
    __tablename__ = "auto_publish_configs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, unique=True, index=True)

    # Configuration du Google Sheet
    spreadsheet_id = Column(String(255), nullable=False)
    range_name = Column(String(100), default="A:Z")

    # Sécurité de publication automatique : la simulation est le défaut.
    # REAL_ALLOWED signifie que l'utilisateur a autorisé une fois pour cette
    # automatisation les publications réelles sans présence au moment prévu.
    publication_mode = Column(String(20), nullable=False, default="SIMULATION", server_default="SIMULATION")
    real_publication_confirmed = Column(Boolean, nullable=False, default=False, server_default="0")

    # Suivi
    last_processed_row = Column(Integer, default=0)  # La dernière ligne qui a été générée
    is_active = Column(Boolean, default=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User")
