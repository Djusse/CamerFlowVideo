"""add safe publication mode to automatic publishing

Revision ID: 8d9e0f1a2b3c
Revises: 7c8d9e0f1a2b
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "8d9e0f1a2b3c"
down_revision: Union[str, Sequence[str], None] = "7c8d9e0f1a2b"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "auto_publish_configs",
        sa.Column(
            "publication_mode",
            sa.String(length=20),
            nullable=False,
            server_default="SIMULATION",
        ),
    )
    op.add_column(
        "auto_publish_configs",
        sa.Column(
            "real_publication_confirmed",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )


def downgrade() -> None:
    op.drop_column("auto_publish_configs", "real_publication_confirmed")
    op.drop_column("auto_publish_configs", "publication_mode")
