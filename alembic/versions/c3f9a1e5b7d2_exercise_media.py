"""exercise media: image_url y video_url

Revision ID: c3f9a1e5b7d2
Revises: b7e2d4c6a8f1
Create Date: 2026-12-16 15:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'c3f9a1e5b7d2'
down_revision: Union[str, Sequence[str], None] = 'b7e2d4c6a8f1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('exercise', sa.Column('image_url', sa.String(length=500), nullable=True))
    op.add_column('exercise', sa.Column('video_url', sa.String(length=500), nullable=True))


def downgrade() -> None:
    op.drop_column('exercise', 'video_url')
    op.drop_column('exercise', 'image_url')
