"""add configurable video colors to company branding"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "c8d5e6f7a901"
down_revision: Union[str, Sequence[str], None] = "b7c9d4e1f203"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.add_column("company_branding", sa.Column("text_color", sa.String(length=7), nullable=True, server_default="#ffffff"))
    op.add_column("company_branding", sa.Column("background_color", sa.String(length=7), nullable=True, server_default="#000000"))

def downgrade() -> None:
    op.drop_column("company_branding", "background_color")
    op.drop_column("company_branding", "text_color")