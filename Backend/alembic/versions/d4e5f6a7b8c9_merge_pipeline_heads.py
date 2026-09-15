"""merge pipeline publication context and review heads

Revision ID: d4e5f6a7b8c9
Revises: b2c3d4e5f607, c2d3e4f5a6b7
Create Date: 2026-09-15 08:49:00.000000
"""

from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "d4e5f6a7b8c9"
down_revision: Union[str, Sequence[str], None] = (
    "b2c3d4e5f607",
    "c2d3e4f5a6b7",
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Unifie les deux branches sans modifier le schéma."""
    pass


def downgrade() -> None:
    """Sépare à nouveau les branches sans modifier le schéma."""
    pass
