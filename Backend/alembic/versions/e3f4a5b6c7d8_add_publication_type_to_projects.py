"""add publication type to projects"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e3f4a5b6c7d8"
down_revision: Union[str, Sequence[str], None] = "d1e2f3a4b5c6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    publication_type = sa.Enum(
        "video",
        "message_linkedin",
        name="publication_type",
    )
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        publication_type.create(bind, checkfirst=True)
    inspector = sa.inspect(bind)
    if "publication_type" not in {
        column["name"] for column in inspector.get_columns("projects")
    }:
        op.add_column(
            "projects",
            sa.Column(
                "publication_type",
                publication_type,
                nullable=False,
                server_default="video",
            ),
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "publication_type" in {
        column["name"] for column in inspector.get_columns("projects")
    }:
        op.drop_column("projects", "publication_type")
    if bind.dialect.name == "postgresql":
        sa.Enum("video", "message_linkedin", name="publication_type").drop(
            bind, checkfirst=True
        )