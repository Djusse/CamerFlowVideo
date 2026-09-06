"""add_project_id_to_pipeline_row

Revision ID: 7a42245de3c9
Revises: a460f1aeffd1
Create Date: 2026-09-04 16:12:29.755252

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7a42245de3c9'
down_revision: Union[str, Sequence[str], None] = 'a460f1aeffd1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Add project_id column to pipeline_rows table
    op.add_column('pipeline_rows', sa.Column('project_id', sa.String(length=36), nullable=True))
    op.create_foreign_key('fk_pipeline_rows_project_id', 'pipeline_rows', 'projects', ['project_id'], ['id'])


def downgrade() -> None:
    """Downgrade schema."""
    # Remove foreign key and project_id column
    op.drop_constraint('fk_pipeline_rows_project_id', 'pipeline_rows', type_='foreignkey')
    op.drop_column('pipeline_rows', 'project_id')
