"""add immutable publication context to Pipeline V2 batches

Revision ID: b2c3d4e5f607
Revises: 9e0f1a2b3c4d
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b2c3d4e5f607"
down_revision: Union[str, Sequence[str], None] = "9e0f1a2b3c4d"
branch_labels = None
depends_on = None


def _column_exists(bind, table_name: str, column_name: str) -> bool:
    inspector = sa.inspect(bind)
    return column_name in {
        column["name"] for column in inspector.get_columns(table_name)
    }


def upgrade() -> None:
    bind = op.get_bind()

    if not _column_exists(bind, "pipeline_batches", "publication_mode"):
        op.add_column(
            "pipeline_batches",
            sa.Column(
                "publication_mode",
                sa.String(length=20),
                nullable=False,
                server_default="SIMULATION",
            ),
        )

    if not _column_exists(bind, "pipeline_batches", "real_publication_confirmed"):
        op.add_column(
            "pipeline_batches",
            sa.Column(
                "real_publication_confirmed",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("0"),
            ),
        )

    if not _column_exists(bind, "pipeline_batches", "source"):
        op.add_column(
            "pipeline_batches",
            sa.Column(
                "source",
                sa.String(length=40),
                nullable=False,
                server_default="excel_direct",
            ),
        )


def downgrade() -> None:
    bind = op.get_bind()
    for column_name in (
        "source",
        "real_publication_confirmed",
        "publication_mode",
    ):
        if _column_exists(bind, "pipeline_batches", column_name):
            op.drop_column("pipeline_batches", column_name)
