"""
Schémas Pydantic pour le branding d'entreprise.
Définit l'identité visuelle et les informations de marque.
Gère les couleurs, polices, logo et informations de contact.
"""

from pydantic import BaseModel, HttpUrl
from typing import Optional, List
from app.core.branding_defaults import DEFAULT_BRANDING


class LogoItem(BaseModel):
    """Représente un logo de la galerie de l'utilisateur."""
    id: str
    url: str
    name: Optional[str] = None
    uploaded_at: Optional[str] = None
    is_default: bool = False


class BackgroundItem(BaseModel):
    """Représente une image de fond de la galerie de l'utilisateur."""
    id: str
    url: str
    name: Optional[str] = None
    uploaded_at: Optional[str] = None


class BackgroundSelection(BaseModel):
    """Identifiants des fonds actifs pour les trois formats vidéo."""
    portrait: Optional[str] = None
    square: Optional[str] = None
    landscape: Optional[str] = None


class BrandingBase(BaseModel):
    """
    Base schema for branding.

    Attributes:
    company_name (Optional[str]): Nom de l'entreprise.
    tagline (Optional[str]): Slogan de l'entreprise.
    website (Optional[str]): Site web de l'entreprise.
    logo_url (Optional[str]): URL du logo actif de l'entreprise.
    primary_color (Optional[str]): Couleur principale de l'entreprise.
    secondary_color (Optional[str]): Couleur secondaire de l'entreprise.
    font_family (Optional[str]): Famille de polices de l'entreprise.
    logos (Optional[List[LogoItem]]): Galerie de logos.
    default_logo_id (Optional[str]): Identifiant du logo actif.
    """
    company_name: Optional[str] = DEFAULT_BRANDING["company_name"]
    tagline: Optional[str] = DEFAULT_BRANDING["tagline"]
    website: Optional[str] = DEFAULT_BRANDING["website"]
    email: Optional[str] = DEFAULT_BRANDING["email"]
    phone: Optional[str] = DEFAULT_BRANDING["phone"]
    secondary_phone: Optional[str] = DEFAULT_BRANDING["secondary_phone"]
    address: Optional[str] = DEFAULT_BRANDING["address"]
    logo_url: Optional[str] = None
    primary_color: Optional[str] = DEFAULT_BRANDING["primary_color"]
    secondary_color: Optional[str] = DEFAULT_BRANDING["secondary_color"]
    text_color: Optional[str] = DEFAULT_BRANDING["text_color"]
    background_color: Optional[str] = DEFAULT_BRANDING["background_color"]
    font_family: Optional[str] = DEFAULT_BRANDING["font_family"]
    logos: Optional[List[LogoItem]] = None
    default_logo_id: Optional[str] = None
    backgrounds: Optional[List[BackgroundItem]] = None
    default_backgrounds: Optional[BackgroundSelection] = None


class BrandingCreate(BrandingBase):
    pass


class BrandingUpdate(BrandingBase):
    pass


class BrandingResponse(BrandingBase):
    id: str
    user_id: str

    class Config:
        from_attributes = True
