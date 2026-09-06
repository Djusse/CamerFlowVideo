"""add_script_caption_to_pipeline_row

Revision ID: 8b53e719fc4a
Revises: 7a42245de3c9
Create Date: 2026-09-04 17:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8b53e719fc4a'
down_revision: Union[str, Sequence[str], None] = '7a42245de3c9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Add script and caption columns to pipeline_rows table
    op.add_column('pipeline_rows', sa.Column('script', sa.Text(), nullable=True))
    op.add_column('pipeline_rows', sa.Column('caption', sa.Text(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    # Remove script and caption columns
    op.drop_column('pipeline_rows', 'caption')
    op.drop_column('pipeline_rows', 'script')
