"""merge_heads

Revision ID: 50bec2d742ae
Revises: 8b53e719fc4a, a4d83af5663c
Create Date: 2026-09-04 16:37:37.982201

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '50bec2d742ae'
down_revision: Union[str, Sequence[str], None] = ('8b53e719fc4a', 'a4d83af5663c')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
