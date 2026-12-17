"""multi gym: tabla gym, user.gym_id y rol GYM_OWNER

Revision ID: a1c4e7b9d2f0
Revises: f3a2f54a633e
Create Date: 2026-12-16 12:00:00

- Crea la tabla `gym`.
- Agrega `user.gym_id` (FK a `gym`, NULL solo para el admin de plataforma).
- Agranda `user.rol` de VARCHAR(8) a VARCHAR(20): el NAME `GYM_OWNER` no entraba.
- Datos: crea el gimnasio "principal" y le asigna todos los usuarios que no son ADMIN,
  para que la base existente siga funcionando como un gimnasio más.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'a1c4e7b9d2f0'
down_revision: Union[str, Sequence[str], None] = 'f3a2f54a633e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'gym',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('slug', sa.String(length=50), nullable=False),
        sa.Column('address', sa.String(length=255), nullable=True),
        sa.Column('phone', sa.String(length=15), nullable=True),
        sa.Column('active', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(getdate())'), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_gym_id'), 'gym', ['id'], unique=False)
    op.create_index(op.f('ix_gym_slug'), 'gym', ['slug'], unique=True)

    op.alter_column('user', 'rol',
                    existing_type=sa.String(length=8),
                    type_=sa.String(length=20),
                    existing_nullable=False)

    op.add_column('user', sa.Column('gym_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_user_gym_id'), 'user', ['gym_id'], unique=False)
    op.create_foreign_key('fk_user_gym_id', 'user', 'gym', ['gym_id'], ['id'])

    # Datos existentes: un gimnasio "principal" para todos los que no son admin de plataforma.
    op.execute("INSERT INTO gym (name, slug, active) VALUES ('Gimnasio principal', 'principal', 1)")
    op.execute(
        "UPDATE [user] SET gym_id = (SELECT id FROM gym WHERE slug = 'principal') "
        "WHERE rol <> 'ADMIN'"
    )


def downgrade() -> None:
    op.execute("UPDATE [user] SET rol = 'ADMIN' WHERE rol = 'GYM_OWNER'")
    op.drop_constraint('fk_user_gym_id', 'user', type_='foreignkey')
    op.drop_index(op.f('ix_user_gym_id'), table_name='user')
    op.drop_column('user', 'gym_id')
    op.alter_column('user', 'rol',
                    existing_type=sa.String(length=20),
                    type_=sa.String(length=8),
                    existing_nullable=False)
    op.drop_index(op.f('ix_gym_slug'), table_name='gym')
    op.drop_index(op.f('ix_gym_id'), table_name='gym')
    op.drop_table('gym')
