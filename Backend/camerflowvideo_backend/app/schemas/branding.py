"""
Schémas Pydantic pour le branding d'entreprise.
Définit l'identité visuelle et les informations de marque.
Gère les couleurs, polices, logo et informations de contact.
"""

from pydantic import BaseModel, HttpUrl
from typing import Optional


class BrandingBase(BaseModel):
    """
    Base schema for branding.
    
    Attributes:
    company_name (Optional[str]): Nom de l'entreprise.
    tagline (Optional[str]): Slogan de l'entreprise.
    website (Optional[str]): Site web de l'entreprise.
    logo_url (Optional[str]): URL du logo de l'entreprise.
    primary_color (Optional[str]): Couleur principale de l'entreprise.
    secondary_color (Optional[str]): Couleur secondaire de l'entreprise.
    font_family (Optional[str]): Famille de polices de l'entreprise.
    """
    company_name: Optional[str] = None
    tagline: Optional[str] = None
    website: Optional[str] = None
    logo_url: Optional[str] = None
    primary_color: Optional[str] = "#2563eb"
    secondary_color: Optional[str] = "#ffffff"
    font_family: Optional[str] = "Roboto"


class BrandingCreate(BrandingBase):
    pass


class BrandingUpdate(BrandingBase):
    pass


class BrandingResponse(BrandingBase):
    id: str
    user_id: str

    class Config:
        from_attributes = True
