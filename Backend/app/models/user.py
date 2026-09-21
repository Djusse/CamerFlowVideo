import uuid
from sqlalchemy import Column, String, Boolean
from app.models.base import Base

from sqlalchemy.orm import relationship

class User(Base):
    """
    Modèle SQLAlchemy représentant un utilisateur du système.
    Contient les informations d'authentification et les relations avec ses projets
    et ses connexions aux réseaux sociaux.
    """
    __tablename__ = "users"

    # UUID unique pour l'utilisateur
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    # Adresse email unique servant d'identifiant de connexion
    email = Column(String(255), unique=True, index=True, nullable=False)
    name = Column(String(255), nullable=True)
    # Rôle (ex: 'user', 'admin') pour la gestion des permissions
    role = Column(String(50), default="user", nullable=False)
    # Mot de passe hashé (ne jamais stocker en clair)
    hashed_password = Column(String(255), nullable=False)
    # Statut du compte (permet de désactiver un utilisateur)
    is_active = Column(Boolean, default=True)

    # Relations inverse avec les projets, les connexions sociales et les jetons de rafraîchissement
    projects = relationship("Project", back_populates="owner", cascade="all, delete-orphan")
    social_connections = relationship("SocialOAuthConnection", back_populates="user", cascade="all, delete-orphan")
    zernio_tiktok_connections = relationship(
        "ZernioTikTokConnection",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    zernio_linkedin_connections = relationship(
        "ZernioLinkedInConnection",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    refresh_tokens = relationship("RefreshToken", back_populates="user", cascade="all, delete-orphan")
    # Préférences vidéo générales (relation 1-1 avec l'utilisateur)
    video_settings = relationship(
        "VideoSettings",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return f"<User(id={self.id}, email={self.email}, name={self.name}, role={self.role})>"
