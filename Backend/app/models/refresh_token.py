"""
Modèle pour les refresh tokens JWT.
Gestion du cycle de vie : expiration, révocation, validation.
Relation avec User pour le suivi des tokens par utilisateur.
Méthodes utilitaires pour vérifier l'état du token.
"""

from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
import uuid

from app.models.base import Base

class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    token = Column(String(255), unique=True, nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    is_revoked = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    revoked_at = Column(DateTime(timezone=True), nullable=True)

    # Relation avec l'utilisateur
    user = relationship("User", back_populates="refresh_tokens")

    def __repr__(self):
        return f"<RefreshToken(token={self.token[:20]}..., user_id={self.user_id}, expires_at={self.expires_at})>"

    def is_expired(self):
        """Vérifie si le token est expiré.
        Gère le cas où MySQL stocke expires_at sans timezone (datetime naïf).
        """
        now = datetime.now(timezone.utc)
        expires = self.expires_at
        # Si expires_at est naïf (pas de timezone, cas MySQL), on le compare sans tz
        if expires is not None and expires.tzinfo is None:
            now = datetime.utcnow()
        return now > expires

    def revoke(self):
        """Révoque le token"""
        self.is_revoked = True
        self.revoked_at = datetime.now(timezone.utc)

    def is_valid(self):
        """Vérifie si le token est valide (non expiré et non révoqué)"""
        return not self.is_expired() and not self.is_revoked
