"""add_pipeline_row_scheduling

Revision ID: a1b2c3d4e5f6
Revises: 4d8b556082c9
Create Date: 2026-09-02 16:00:00.000000

Ajoute la planification Pipeline V2 :
  - statut SCHEDULED sur pipeline_rows.status
  - colonne date_publication
  - colonne excel_snapshot (JSON) pour rejouer la ligne Excel à l'échéance
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "4d8b556082c9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Nouvelles colonnes
    op.add_column(
        "pipeline_rows",
        sa.Column(
            "date_publication",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
    )
    op.add_column(
        "pipeline_rows",
        sa.Column("excel_snapshot", sa.JSON(), nullable=True),
    )

    # Étendre l'enum MySQL pipelinestatus (no-op sur SQLite)
    bind = op.get_bind()
    if bind.dialect.name == "mysql":
        op.execute(
            "ALTER TABLE pipeline_rows MODIFY COLUMN status "
            "ENUM('PENDING','SCHEDULED','ROUTING','GENERATING','TTS','SRT',"
            "'COMPOSING','PUBLISHING','PUBLISHED','FAILED') NOT NULL"
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "mysql":
        op.execute(
            "UPDATE pipeline_rows SET status='PENDING' WHERE status='SCHEDULED'"
        )
        op.execute(
            "ALTER TABLE pipeline_rows MODIFY COLUMN status "
            "ENUM('PENDING','ROUTING','GENERATING','TTS','SRT',"
            "'COMPOSING','PUBLISHING','PUBLISHED','FAILED') NOT NULL"
        )

    op.drop_column("pipeline_rows", "excel_snapshot")
    op.drop_column("pipeline_rows", "date_publication")
