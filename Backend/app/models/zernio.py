"""Modèles de connexion aux réseaux sociaux via Zernio."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Column, DateTime, ForeignKey, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from app.models.base import Base


class ZernioTikTokConnection(Base):
    """Compte TikTok relié à un profil Zernio pour un utilisateur CamerFlow.

    La clé API Zernio reste une configuration backend globale et n'est jamais
    stockée dans cette table ni exposée au frontend. Les champs JSON conservent
    les capacités retournées par ``creator-info`` afin de réutiliser la
    validation avant les publications automatiques Excel et Google Sheets.
    """

    __tablename__ = "zernio_tiktok_connections"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "profile_id",
            name="uq_zernio_tiktok_connection_user_profile",
        ),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)

    # Identifiants Zernio/TikTok nécessaires aux appels API.
    profile_id = Column(String(255), nullable=False, index=True)
    account_id = Column(String(255), nullable=True, index=True)
    tiktok_handle = Column(String(255), nullable=True)
    display_name = Column(String(255), nullable=True)

    # Métadonnées de connexion et permissions accordées.
    scopes = Column(JSON, nullable=True)
    connection_status = Column(String(20), nullable=False, default="CONNECTED")
    last_error = Column(Text, nullable=True)

    # Dernière réponse creator-info utilisée pour contrôler la publication publique.
    creator_info = Column(JSON, nullable=True)
    creator_info_synced_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False,
    )

    user = relationship("User", back_populates="zernio_tiktok_connections")

    def creator_capability(self, key: str, default: Any = None) -> Any:
        """Lit une capacité ``creator-info`` sans dépendre de sa structure exacte."""
        if not isinstance(self.creator_info, dict):
            return default
        return self.creator_info.get(key, default)


class ZernioLinkedInConnection(Base):
    """Compte LinkedIn Zernio associé à une page entreprise.

    Zernio conserve les jetons LinkedIn. CamerFlow ne mémorise que les
    identifiants nécessaires pour cibler le bon compte et la bonne organisation.
    """

    __tablename__ = "zernio_linkedin_connections"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "organization_urn",
            name="uq_zernio_linkedin_connection_user_organization",
        ),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)

    profile_id = Column(String(255), nullable=False, index=True)
    account_id = Column(String(255), nullable=False, index=True)
    organization_urn = Column(String(255), nullable=False, index=True)
    organization_name = Column(String(255), nullable=True)
    display_name = Column(String(255), nullable=True)

    scopes = Column(JSON, nullable=True)
    connection_status = Column(String(20), nullable=False, default="CONNECTED")
    last_error = Column(Text, nullable=True)
    account_health = Column(JSON, nullable=True)
    account_health_synced_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False,
    )

    user = relationship("User", back_populates="zernio_linkedin_connections")

    def health_capability(self, key: str, default: Any = None) -> Any:
        if not isinstance(self.account_health, dict):
            return default
        return self.account_health.get(key, default)
