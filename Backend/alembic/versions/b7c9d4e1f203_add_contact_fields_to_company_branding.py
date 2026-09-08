"""add contact fields to company branding

Revision ID: b7c9d4e1f203
Revises: 50bec2d742ae
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b7c9d4e1f203"
down_revision: Union[str, Sequence[str], None] = "50bec2d742ae"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("company_branding", sa.Column("email", sa.String(length=255), nullable=True))
    op.add_column("company_branding", sa.Column("phone", sa.String(length=100), nullable=True))
    op.add_column("company_branding", sa.Column("secondary_phone", sa.String(length=100), nullable=True))
    op.add_column("company_branding", sa.Column("address", sa.String(length=500), nullable=True))


def downgrade() -> None:
    op.drop_column("company_branding", "address")
    op.drop_column("company_branding", "secondary_phone")
    op.drop_column("company_branding", "phone")
    op.drop_column("company_branding", "email")