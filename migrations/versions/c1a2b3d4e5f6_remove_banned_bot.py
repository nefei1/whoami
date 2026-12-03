"""Remove the obsolete banned_bot user flag.

Revision ID: c1a2b3d4e5f6
Revises: 90eb8ec9feb8
Create Date: 2026-11-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

revision: str = "c1a2b3d4e5f6"
down_revision: str | Sequence[str] | None = "90eb8ec9feb8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    if "User" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("User")}
    if "banned_bot" in columns:
        op.drop_column("User", "banned_bot")


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    if "User" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("User")}
    if "banned_bot" not in columns:
        op.add_column(
            "User",
            sa.Column("banned_bot", sa.Boolean(), nullable=False, server_default=sa.false()),
        )
        op.alter_column("User", "banned_bot", server_default=None)
