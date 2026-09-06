"""add_script_caption_to_pipeline_row

Revision ID: a4d83af5663c
Revises: 7a42245de3c9
Create Date: 2026-09-04 16:37:15.409919

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a4d83af5663c'
down_revision: Union[str, Sequence[str], None] = '7a42245de3c9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
