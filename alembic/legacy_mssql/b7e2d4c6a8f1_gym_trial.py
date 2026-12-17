"""gym trial: plan_status y trial_ends_at

Revision ID: b7e2d4c6a8f1
Revises: a1c4e7b9d2f0
Create Date: 2026-12-16 14:00:00

Los gimnasios existentes quedan en ACTIVE (server_default con el NAME del enum).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'b7e2d4c6a8f1'
down_revision: Union[str, Sequence[str], None] = 'a1c4e7b9d2f0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('gym', sa.Column('plan_status', sa.String(length=20), nullable=False,
                                   server_default='ACTIVE'))
    op.add_column('gym', sa.Column('trial_ends_at', sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    # SQL Server crea un constraint de default con nombre automático: hay que borrarlo antes.
    op.execute("""
        DECLARE @c sysname;
        SELECT @c = dc.name FROM sys.default_constraints dc
        JOIN sys.columns col ON col.default_object_id = dc.object_id
        WHERE dc.parent_object_id = OBJECT_ID('gym') AND col.name = 'plan_status';
        IF @c IS NOT NULL EXEC('ALTER TABLE gym DROP CONSTRAINT ' + @c);
    """)
    op.drop_column('gym', 'trial_ends_at')
    op.drop_column('gym', 'plan_status')
