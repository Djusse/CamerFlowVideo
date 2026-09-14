"""add pipeline review gate

Revision ID: c2d3e4f5a6b7
Revises: b5c6d7e8f901
Create Date: 2026-09-13 00:26:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c2d3e4f5a6b7"
down_revision: Union[str, Sequence[str], None] = "b5c6d7e8f901"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "mysql":
        op.execute(
            "ALTER TABLE pipeline_rows MODIFY COLUMN status "
            "ENUM('REVIEW_PENDING','REVIEWED','PENDING','SCHEDULED','ROUTING',"
            "'GENERATING','TTS','SRT','COMPOSING','PUBLISHING','PUBLISHED','FAILED') NOT NULL"
        )

    op.add_column(
        "pipeline_rows",
        sa.Column("reviewed_by", sa.String(length=36), nullable=True),
    )
    op.add_column(
        "pipeline_rows",
        sa.Column("reviewed_at", sa.DateTime(), nullable=True),
    )
    op.create_foreign_key(
        "fk_pipeline_rows_reviewed_by_users",
        "pipeline_rows",
        "users",
        ["reviewed_by"],
        ["id"],
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "mysql":
        op.execute(
            "UPDATE pipeline_rows SET status='PENDING' "
            "WHERE status IN ('REVIEW_PENDING','REVIEWED')"
        )

    op.drop_constraint(
        "fk_pipeline_rows_reviewed_by_users",
        "pipeline_rows",
        type="foreignkey",
    )
    op.drop_column("pipeline_rows", "reviewed_at")
    op.drop_column("pipeline_rows", "reviewed_by")

    if bind.dialect.name == "mysql":
        op.execute(
            "ALTER TABLE pipeline_rows MODIFY COLUMN status "
            "ENUM('PENDING','SCHEDULED','ROUTING','GENERATING','TTS','SRT',"
            "'COMPOSING','PUBLISHING','PUBLISHED','FAILED') NOT NULL"
        )
