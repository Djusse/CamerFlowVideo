"""add Zernio TikTok connection storage

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-09-15 09:28:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e5f6a7b8c9d0"
down_revision: Union[str, Sequence[str], None] = "d4e5f6a7b8c9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _table_exists(bind, table_name: str) -> bool:
    return sa.inspect(bind).has_table(table_name)


def upgrade() -> None:
    bind = op.get_bind()
    if _table_exists(bind, "zernio_tiktok_connections"):
        return

    op.create_table(
        "zernio_tiktok_connections",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("profile_id", sa.String(length=255), nullable=False),
        sa.Column("account_id", sa.String(length=255), nullable=True),
        sa.Column("tiktok_handle", sa.String(length=255), nullable=True),
        sa.Column("display_name", sa.String(length=255), nullable=True),
        sa.Column("scopes", sa.JSON(), nullable=True),
        sa.Column(
            "connection_status",
            sa.String(length=20),
            nullable=False,
            server_default="CONNECTED",
        ),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("creator_info", sa.JSON(), nullable=True),
        sa.Column("creator_info_synced_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id",
            "profile_id",
            name="uq_zernio_tiktok_connection_user_profile",
        ),
    )
    op.create_index(
        "ix_zernio_tiktok_connections_user_id",
        "zernio_tiktok_connections",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_zernio_tiktok_connections_profile_id",
        "zernio_tiktok_connections",
        ["profile_id"],
        unique=False,
    )
    op.create_index(
        "ix_zernio_tiktok_connections_account_id",
        "zernio_tiktok_connections",
        ["account_id"],
        unique=False,
    )


def downgrade() -> None:
    bind = op.get_bind()
    if not _table_exists(bind, "zernio_tiktok_connections"):
        return

    op.drop_index(
        "ix_zernio_tiktok_connections_account_id",
        table_name="zernio_tiktok_connections",
    )
    op.drop_index(
        "ix_zernio_tiktok_connections_profile_id",
        table_name="zernio_tiktok_connections",
    )
    op.drop_index(
        "ix_zernio_tiktok_connections_user_id",
        table_name="zernio_tiktok_connections",
    )
    op.drop_table("zernio_tiktok_connections")
