"""add_pipeline_v2_models

Revision ID: 4d8b556082c9
Revises: 
Create Date: 2026-09-01 17:19:42.763929

Crée les trois tables du Pipeline V2 :
  - prompt_templates  (PromptTemplate)
  - pipeline_batches  (PipelineBatch)
  - pipeline_rows     (PipelineRow)
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '4d8b556082c9'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Crée les tables Pipeline V2."""
    # --- prompt_templates ---------------------------------------------------
    op.create_table(
        'prompt_templates',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('category', sa.String(length=10), nullable=False),
        sa.Column('content_type', sa.String(length=50), nullable=False),
        sa.Column('platform', sa.String(length=20), nullable=False),
        sa.Column('publication_type', sa.String(length=20), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('default_body', sa.Text(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )

    # --- pipeline_batches ---------------------------------------------------
    op.create_table(
        'pipeline_batches',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('user_id', sa.String(length=36), nullable=False),
        sa.Column('filename', sa.String(length=255), nullable=True),
        sa.Column('total_rows', sa.Integer(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )

    # --- pipeline_rows ------------------------------------------------------
    op.create_table(
        'pipeline_rows',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('batch_id', sa.String(length=36), nullable=False),
        sa.Column('user_id', sa.String(length=36), nullable=False),
        sa.Column('row_number', sa.Integer(), nullable=False),
        sa.Column('id_video', sa.String(length=255), nullable=True),
        sa.Column('type_publication', sa.String(length=30), nullable=False),
        sa.Column('plateforme_cible', sa.String(length=30), nullable=False),
        sa.Column(
            'status',
            sa.Enum(
                'PENDING', 'ROUTING', 'GENERATING', 'TTS', 'SRT',
                'COMPOSING', 'PUBLISHING', 'PUBLISHED', 'FAILED',
                name='pipelinestatus',
            ),
            nullable=False,
        ),
        sa.Column('current_step', sa.String(length=50), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('published_url', sa.String(length=1024), nullable=True),
        sa.Column('log_data', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['batch_id'], ['pipeline_batches.id']),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        op.f('ix_pipeline_rows_batch_id'),
        'pipeline_rows',
        ['batch_id'],
        unique=False,
    )


def downgrade() -> None:
    """Supprime les tables Pipeline V2."""
    op.drop_index(op.f('ix_pipeline_rows_batch_id'), table_name='pipeline_rows')
    op.drop_table('pipeline_rows')
    op.drop_table('pipeline_batches')
    op.drop_table('prompt_templates')
