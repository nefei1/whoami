"""Add banned_bot

Revision ID: 90eb8ec9feb8
Revises:
Create Date: 2025-10-26 08:16:05.607206

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

from bot.db import Base

revision: str = '90eb8ec9feb8'
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Bootstrap a fresh database or add banned_bot to an existing schema."""
    bind = op.get_bind()
    inspector = inspect(bind)
    tables = set(inspector.get_table_names())

    if "User" not in tables:
        Base.metadata.create_all(bind)
        return

    columns = {column["name"] for column in inspector.get_columns("User")}
    if "banned_bot" not in columns:
        op.add_column("User", sa.Column("banned_bot", sa.Boolean(), nullable=True))
        users = sa.table("User", sa.column("banned_bot", sa.Boolean()))
        op.execute(users.update().values(banned_bot=False))
        op.alter_column("User", "banned_bot", nullable=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('User', 'banned_bot')

    