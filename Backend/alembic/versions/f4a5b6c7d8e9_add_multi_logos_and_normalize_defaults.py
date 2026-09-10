"""add multi-logos, normalize branding colors and default quality to test

Revision ID: f4a5b6c7d8e9
Revises: e3f4a5b6c7d8
Create Date: 2026-09-10 02:14:00.000000

Cette migration :
- ajoute la galerie de logos (`logos`, `default_logo_id`) au branding ;
- normalise les couleurs vidéo par défaut (#ffffff / #000000) ;
- passe la qualité vidéo par défaut à `test` (lignes existantes incluses).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "f4a5b6c7d8e9"
down_revision: Union[str, Sequence[str], None] = "e3f4a5b6c7d8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # --- Multi-logos ---
    op.add_column("company_branding", sa.Column("logos", sa.JSON(), nullable=True))
    op.add_column(
        "company_branding",
        sa.Column("default_logo_id", sa.String(length=36), nullable=True),
    )

    # --- Normalisation des couleurs vidéo par défaut ---
    # Corrige les server_default inversés de la migration c8d5e6f7a901 et
    # garantit fond blanc (#ffffff) / texte noir (#000000) partout.
    op.alter_column(
        "company_branding",
        "text_color",
        existing_type=sa.String(length=7),
        server_default="#000000",
        existing_nullable=True,
    )
    op.alter_column(
        "company_branding",
        "background_color",
        existing_type=sa.String(length=7),
        server_default="#ffffff",
        existing_nullable=True,
    )
    op.execute(
        "UPDATE company_branding SET text_color = '#000000' "
        "WHERE text_color IS NULL OR text_color = ''"
    )
    op.execute(
        "UPDATE company_branding SET background_color = '#ffffff' "
        "WHERE background_color IS NULL OR background_color = ''"
    )

    # --- Qualité vidéo par défaut : test ---
    op.alter_column(
        "video_settings",
        "quality",
        existing_type=sa.String(length=10),
        server_default="test",
        existing_nullable=False,
    )
    # Aucune UI de qualité n'existait : toutes les lignes sont des défauts.
    op.execute("UPDATE video_settings SET quality = 'test' WHERE quality IS NULL OR quality = 'medium'")


def downgrade() -> None:
    op.alter_column(
        "video_settings",
        "quality",
        existing_type=sa.String(length=10),
        server_default="medium",
        existing_nullable=False,
    )
    op.alter_column(
        "company_branding",
        "background_color",
        existing_type=sa.String(length=7),
        server_default="#000000",
        existing_nullable=True,
    )
    op.alter_column(
        "company_branding",
        "text_color",
        existing_type=sa.String(length=7),
        server_default="#ffffff",
        existing_nullable=True,
    )
    op.drop_column("company_branding", "default_logo_id")
    op.drop_column("company_branding", "logos")
