"""
Modèles de données pour la gestion des connexions OAuth et le suivi des publications sociales.
Gère le stockage sécurisé des jetons (tokens) et l'état des posts envoyés aux plateformes.
"""

from sqlalchemy import Column, String, DateTime, Text, ForeignKey, Enum as SQLEnum, Integer
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
import enum

from app.models.base import Base

class ProviderName(enum.Enum):
    """Énumération des réseaux sociaux officiellement supportés."""
    TIKTOK = "tiktok"
    LINKEDIN = "linkedin"
    YOUTUBE = "youtube"
    FACEBOOK = "facebook"
    INSTAGRAM = "instagram"

class ConnectionStatus(enum.Enum):
    """Différents états d'une connexion OAuth entre le système et une plateforme tierce."""
    CONNECTED = "CONNECTED" # Connexion active et valide
    EXPIRED = "EXPIRED"     # Jeton d'accès expiré
    REVOKED = "REVOKED"     # Accès révoqué par l'utilisateur
    FAILED = "FAILED"       # Échec technique d'authentification

class SocialOAuthConnection(Base):
    """
    Table stockant les informations d'authentification OAuth des utilisateurs.
    Les tokens sont stockés sous forme chiffrée pour garantir la sécurité des comptes tiers.
    """
    __tablename__ = "social_oauth_connections"

    # UUID compatible MySQL
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    
    # Nom du fournisseur (tiktok, linkedin, youtube)
    provider_name = Column(String(50), nullable=False)
    
    # Identifiant unique de l'utilisateur sur la plateforme distante
    provider_account_id = Column(String(255), nullable=False)

    # Tokens chiffrés (Fernet) pour éviter les fuites en clair en base
    access_token_cipher = Column(Text, nullable=False)
    refresh_token_cipher = Column(Text, nullable=True)

    # Cycle de vie du token
    token_expires_at = Column(DateTime, nullable=True)
    connection_status = Column(String(20), default="CONNECTED")

    # Horodatages
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relation vers le propriétaire du compte
    user = relationship("User", back_populates="social_connections")


class SocialPost(Base):
    """
    Table de suivi des publications (Posts).
    Enregistre les détails de chaque tentative de publication d'une vidéo sur un réseau social.
    """
    __tablename__ = "social_posts"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    # Les messages LinkedIn Zernio sont des publications sans média.
    video_version_id = Column(Integer, ForeignKey("video_versions.id"), nullable=True)
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=True)
    
    # Plateforme cible (ex: linkedin)
    provider_name = Column(String(50), nullable=False)

    # Information de retour de la plateforme après publication
    post_id = Column(String(255), nullable=True)   # ID officiel du post (ex: share ID LinkedIn)
    post_url = Column(Text, nullable=True)          # Lien direct vers le post public
    status = Column(String(50), default="pending")  # pending, processing, published, failed

    # Contenu textuel associé
    title = Column(Text, nullable=True)             # Titre de la publication (si applicable)
    description = Column(Text, nullable=True)       # Légende ou corps du message
    privacy_level = Column(String(50), default="PUBLIC_TO_EVERYONE")

    # Gestion temporelle
    scheduled_at = Column(DateTime, nullable=True)  # Date/heure prévue (planification)
    published_at = Column(DateTime, nullable=True)  # Date/heure effective de publication

    # Gestion des erreurs et tentatives
    error_message = Column(Text, nullable=True)     # Message d'erreur brut de l'API sociale
    retry_count = Column(Integer, default=0)        # Nombre de tentatives de renvoi en cas d'échec

    # Horodatages techniques
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relations database
    user = relationship("User")
    video_version = relationship("VideoVersion")
    project = relationship("Project")
