"""repair automatic publication mode columns

Revision ID: 9e0f1a2b3c4d
Revises: 50bec2d742ae

The model was deployed before the migration adding the automatic publication
mode was applied on some installations. This corrective migration is safe on
both schemas: it only adds columns that are missing.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "9e0f1a2b3c4d"
down_revision: Union[str, Sequence[str], None] = (
    "50bec2d742ae",
    "8d9e0f1a2b3c",
)
branch_labels = None
depends_on = None


def _column_exists(bind, table_name: str, column_name: str) -> bool:
    inspector = sa.inspect(bind)
    return column_name in {column["name"] for column in inspector.get_columns(table_name)}


def upgrade() -> None:
    bind = op.get_bind()
    if not _column_exists(bind, "auto_publish_configs", "publication_mode"):
        op.add_column(
            "auto_publish_configs",
            sa.Column(
                "publication_mode",
                sa.String(length=20),
                nullable=False,
                server_default="SIMULATION",
            ),
        )
    if not _column_exists(bind, "auto_publish_configs", "real_publication_confirmed"):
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
    bind = op.get_bind()
    if _column_exists(bind, "auto_publish_configs", "real_publication_confirmed"):
        op.drop_column("auto_publish_configs", "real_publication_confirmed")
    if _column_exists(bind, "auto_publish_configs", "publication_mode"):
        op.drop_column("auto_publish_configs", "publication_mode")
