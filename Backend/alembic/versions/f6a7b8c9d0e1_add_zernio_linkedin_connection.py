"""add Zernio LinkedIn company connection storage

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d0
Create Date: 2026-09-20 19:15:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f6a7b8c9d0e1"
down_revision: Union[str, Sequence[str], None] = "e5f6a7b8c9d0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _table_exists(bind, table_name: str) -> bool:
    return sa.inspect(bind).has_table(table_name)


def upgrade() -> None:
    bind = op.get_bind()
    if _table_exists(bind, "social_posts"):
        with op.batch_alter_table("social_posts") as batch_op:
            batch_op.alter_column(
                "video_version_id",
                existing_type=sa.Integer(),
                nullable=True,
            )
    if _table_exists(bind, "zernio_linkedin_connections"):
        return

    op.create_table(
        "zernio_linkedin_connections",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("profile_id", sa.String(length=255), nullable=False),
        sa.Column("account_id", sa.String(length=255), nullable=False),
        sa.Column("organization_urn", sa.String(length=255), nullable=False),
        sa.Column("organization_name", sa.String(length=255), nullable=True),
        sa.Column("display_name", sa.String(length=255), nullable=True),
        sa.Column("scopes", sa.JSON(), nullable=True),
        sa.Column(
            "connection_status",
            sa.String(length=20),
            nullable=False,
            server_default="CONNECTED",
        ),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("account_health", sa.JSON(), nullable=True),
        sa.Column("account_health_synced_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id",
            "organization_urn",
            name="uq_zernio_linkedin_connection_user_organization",
        ),
    )
    for field in ("user_id", "profile_id", "account_id", "organization_urn"):
        op.create_index(
            f"ix_zernio_linkedin_connections_{field}",
            "zernio_linkedin_connections",
            [field],
            unique=False,
        )


def downgrade() -> None:
    bind = op.get_bind()
    if not _table_exists(bind, "zernio_linkedin_connections"):
        return
    for field in ("organization_urn", "account_id", "profile_id", "user_id"):
        op.drop_index(
            f"ix_zernio_linkedin_connections_{field}",
            table_name="zernio_linkedin_connections",
        )
    op.drop_table("zernio_linkedin_connections")
    if _table_exists(bind, "social_posts"):
        with op.batch_alter_table("social_posts") as batch_op:
            batch_op.alter_column(
                "video_version_id",
                existing_type=sa.Integer(),
                nullable=False,
            )
