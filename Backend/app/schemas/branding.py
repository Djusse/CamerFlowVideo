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
    company_name: Optional[str] = "Megasoft"
    tagline: Optional[str] = "amour, justice et intégrité"
    website: Optional[str] = "www.megasoftcm.com"
    email: Optional[str] = "megasoft@megasoftcm.com"
    phone: Optional[str] = "(+237) 222 318 123"
    secondary_phone: Optional[str] = "657 355 858"
    address: Optional[str] = "YAOUNDE - PO BOX: 7136"
    logo_url: Optional[str] = None
    primary_color: Optional[str] = "#ffffff"
    secondary_color: Optional[str] = "#000000"
    text_color: Optional[str] = "#000000"
    background_color: Optional[str] = "#ffffff"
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
