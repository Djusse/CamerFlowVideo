"""add video background galleries to company branding

Revision ID: b5c6d7e8f901
Revises: 9e0f1a2b3c4d
Create Date: 2026-09-12 16:00:00.000000

Ajoute une galerie d'images de fond et une sélection active par format vidéo.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b5c6d7e8f901"
down_revision: Union[str, Sequence[str], None] = "9e0f1a2b3c4d"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "company_branding",
        sa.Column("backgrounds", sa.JSON(), nullable=True),
    )
    op.add_column(
        "company_branding",
        sa.Column("default_backgrounds", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("company_branding", "default_backgrounds")
    op.drop_column("company_branding", "backgrounds")
