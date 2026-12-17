"""model runtime (server or browser)

Revision ID: a3c1d9e2b7f4
Revises: f90801430254
Create Date: 2026-12-17 23:30:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'a3c1d9e2b7f4'
down_revision: Union[str, Sequence[str], None] = 'f90801430254'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('model_versions') as batch:
        batch.add_column(sa.Column('runtime', sa.String(length=20), server_default='server', nullable=False))


def downgrade() -> None:
    with op.batch_alter_table('model_versions') as batch:
        batch.drop_column('runtime')
