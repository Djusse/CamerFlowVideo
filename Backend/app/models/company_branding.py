import uuid
from sqlalchemy import Column, String, ForeignKey
from sqlalchemy.orm import relationship
from app.models.base import Base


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
    company_name = Column(String(255), nullable=True, default="Megasoft") # Nom de la société
    tagline = Column(String(500), nullable=True, default="amour, justice et intégrité")       # Slogan ou base-line
    website = Column(String(500), nullable=True, default="www.megasoftcm.com")      # URL du site web
    email = Column(String(255), nullable=True, default="megasoft@megasoftcm.com")
    phone = Column(String(100), nullable=True, default="(+237) 222 318 123")
    secondary_phone = Column(String(100), nullable=True, default="657 355 858")
    address = Column(String(500), nullable=True, default="YAOUNDE - PO BOX: 7136")

    # --- Éléments Graphiques ---
    logo_url = Column(String(1024), nullable=True)     # URL du logo stocké sur MinIO
    primary_color = Column(String(7), default="#ffffff")   # Code hex couleur principale
    secondary_color = Column(String(7), default="#000000") # Code hex couleur secondaire
    text_color = Column(String(7), default="#000000")
    background_color = Column(String(7), default="#ffffff")

    # --- Préférences de Style ---
    font_family = Column(String(100), default="Roboto") # Police de caractère par défaut

    # Relation inverse vers l'utilisateur
    user = relationship("User", backref="company_branding")

    def __repr__(self):
        return f"<CompanyBranding(user_id={self.user_id}, company={self.company_name})>"
