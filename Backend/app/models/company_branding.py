import uuid
from sqlalchemy import Column, String, ForeignKey, JSON
from sqlalchemy.orm import relationship
from app.models.base import Base
from app.core.branding_defaults import DEFAULT_BRANDING


class CompanyBranding(Base):
    """
    Modèle représentant l'identité visuelle d'une entreprise (Branding).
    Ces informations (logo, couleurs, polices) sont automatiquement injectées
    dans les modèles vidéo lors du rendu final pour assurer une cohérence de marque.
    """
    __tablename__ = "company_branding"

    # Identifiant unique UUID
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Liaison univoque avec l'utilisateur (chaque compte a son propre branding)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, unique=True)

    # --- Identité Institutionnelle ---
    company_name = Column(String(255), nullable=True, default=DEFAULT_BRANDING["company_name"])  # Nom de la société
    tagline = Column(String(500), nullable=True, default=DEFAULT_BRANDING["tagline"])             # Slogan ou base-line
    website = Column(String(500), nullable=True, default=DEFAULT_BRANDING["website"])             # URL du site web
    email = Column(String(255), nullable=True, default=DEFAULT_BRANDING["email"])
    phone = Column(String(100), nullable=True, default=DEFAULT_BRANDING["phone"])
    secondary_phone = Column(String(100), nullable=True, default=DEFAULT_BRANDING["secondary_phone"])
    address = Column(String(500), nullable=True, default=DEFAULT_BRANDING["address"])

    # --- Éléments Graphiques ---
    logo_url = Column(String(1024), nullable=True)     # URL du logo actif (synchronisé avec le logo par défaut)
    primary_color = Column(String(7), default=DEFAULT_BRANDING["primary_color"])       # Code hex couleur principale
    secondary_color = Column(String(7), default=DEFAULT_BRANDING["secondary_color"])   # Code hex couleur secondaire
    text_color = Column(String(7), default=DEFAULT_BRANDING["text_color"])
    background_color = Column(String(7), default=DEFAULT_BRANDING["background_color"])

    # --- Multi-logos ---
    # Galerie de logos : liste de dictionnaires { id, url, name, uploaded_at }
    logos = Column(JSON, nullable=True, default=list)
    # Identifiant du logo actif (utilisé pour les vidéos)
    default_logo_id = Column(String(36), nullable=True)

    # --- Fonds vidéo par format ---
    # Galerie de fonds : liste de dictionnaires { id, url, name, uploaded_at }
    backgrounds = Column(JSON, nullable=True, default=list)
    # Sélection active par format : { portrait, square, landscape }
    default_backgrounds = Column(JSON, nullable=True, default=dict)

    # --- Préférences de Style ---
    font_family = Column(String(100), default=DEFAULT_BRANDING["font_family"]) # Police de caractère par défaut

    # Relation inverse vers l'utilisateur
    user = relationship("User", backref="company_branding")

    def __repr__(self):
        return f"<CompanyBranding(user_id={self.user_id}, company={self.company_name})>"
