"""
Modèle SQLAlchemy pour les templates de prompts éditables.
Chaque template correspond à un document type (doc1/doc2/doc3) et peut être
personnalisé par l'utilisateur via l'interface d'administration. Le champ
`default_body` conserve le contenu d'origine pour permettre un reset complet.
"""

import uuid
from datetime import datetime

from sqlalchemy import Column, String, Text, DateTime

from app.models.base import Base


class PromptTemplate(Base):
    """
    Template de prompt pour la génération IA du Pipeline V2.

    Attributs :
        id              : Identifiant unique UUID (PK)
        name            : Nom lisible du template (ex: "Document 1 — Logiciel TikTok")
        category        : Type de document — "doc1" | "doc2" | "doc3"
        content_type    : Valeur de type_contenu ciblée ou "all"
        platform        : Plateforme cible — "TikTok" | "Facebook" | "LinkedIn" | "all"
        publication_type: Type de publication — "video" | "message_linkedin" | "all"
        body            : Corps du template (éditable par l'admin)
        default_body    : Corps original immuable (seed initial, utilisé pour le reset)
        updated_at      : Date de dernière modification
    """

    __tablename__ = "prompt_templates"

    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    name = Column(String(255), nullable=False)

    # Catégorie du document : "doc1" (logiciel), "doc2" (formation), "doc3" (branding/educatif)
    category = Column(String(10), nullable=False)

    # Valeur de type_contenu correspondante ou "all" pour un template générique
    content_type = Column(String(50), nullable=False)

    # Plateforme cible ou "all"
    platform = Column(String(20), nullable=False)

    # Type de publication ou "all"
    publication_type = Column(String(20), nullable=False)

    # Corps éditable du template (contient les variables {{variable}})
    body = Column(Text, nullable=False)

    # Corps original immuable — sert uniquement au reset, ne doit jamais être modifié
    default_body = Column(Text, nullable=False)

    updated_at = Column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    def __repr__(self) -> str:
        return (
            f"<PromptTemplate(id={self.id!r}, name={self.name!r}, "
            f"category={self.category!r}, platform={self.platform!r})>"
        )
