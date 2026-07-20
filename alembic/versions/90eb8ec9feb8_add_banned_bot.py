"""Add banned_bot

Revision ID: 90eb8ec9feb8
Revises: 
Create Date: 2025-10-26 08:16:05.607206

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from src.db import User


# revision identifiers, used by Alembic.
revision: str = '90eb8ec9feb8'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('User', sa.Column('banned_bot', sa.Boolean(), nullable=True))

    users = sa.table('User', sa.column("banned_bot", sa.Boolean()))
    op.execute(users.update().values(banned_bot=False))
    op.alter_column("User", 'banned_bot', nullable=False)

def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('User', 'banned_bot')
    
    