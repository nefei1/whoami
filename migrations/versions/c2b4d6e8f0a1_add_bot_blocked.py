"""Add bot_blocked user state.

Revision ID: c2b4d6e8f0a1
Revises: c1a2b3d4e5f6
Create Date: 2026-11-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

revision: str = "c2b4d6e8f0a1"
down_revision: str | Sequence[str] | None = "c1a2b3d4e5f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    if "User" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("User")}
    if "bot_blocked" not in columns:
        op.add_column(
            "User",
            sa.Column("bot_blocked", sa.Boolean(), nullable=False, server_default=sa.false()),
        )
        op.alter_column("User", "bot_blocked", server_default=None)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    if "User" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("User")}
    if "bot_blocked" in columns:
        op.drop_column("User", "bot_blocked")
