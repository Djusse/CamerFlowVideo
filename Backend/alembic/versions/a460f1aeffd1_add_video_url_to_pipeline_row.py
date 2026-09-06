"""add_video_url_to_pipeline_row

Revision ID: a460f1aeffd1
Revises: a1b2c3d4e5f6
Create Date: 2026-09-04 15:54:06.440631

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a460f1aeffd1'
down_revision: Union[str, Sequence[str], None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Add video_url column to pipeline_rows table
    op.add_column('pipeline_rows', sa.Column('video_url', sa.String(length=1024), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    # Remove video_url column from pipeline_rows table
    op.drop_column('pipeline_rows', 'video_url')
