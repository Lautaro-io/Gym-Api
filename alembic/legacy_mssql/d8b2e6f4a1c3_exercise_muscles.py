"""exercise muscles: primary_muscles y secondary_muscles

Revision ID: d8b2e6f4a1c3
Revises: c3f9a1e5b7d2
Create Date: 2026-12-16 16:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'd8b2e6f4a1c3'
down_revision: Union[str, Sequence[str], None] = 'c3f9a1e5b7d2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('exercise', sa.Column('primary_muscles', sa.String(length=255), nullable=True))
    op.add_column('exercise', sa.Column('secondary_muscles', sa.String(length=255), nullable=True))


def downgrade() -> None:
    op.drop_column('exercise', 'secondary_muscles')
    op.drop_column('exercise', 'primary_muscles')
