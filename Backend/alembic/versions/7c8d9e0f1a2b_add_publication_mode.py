"""add safe per-user social publication mode

Revision ID: 7c8d9e0f1a2b
Revises: f4a5b6c7d8e9
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "7c8d9e0f1a2b"
down_revision: Union[str, Sequence[str], None] = "f4a5b6c7d8e9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "video_settings",
        sa.Column(
            "publication_mode",
            sa.String(length=20),
            nullable=False,
            server_default="SIMULATION",
        ),
    )


def downgrade() -> None:
    op.drop_column("video_settings", "publication_mode")
