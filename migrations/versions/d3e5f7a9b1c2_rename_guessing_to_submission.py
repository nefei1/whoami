"""Rename guessing terminology for the word-submission stage.

Revision ID: d3e5f7a9b1c2
Revises: c2b4d6e8f0a1
Create Date: 2026-11-26
"""

from collections.abc import Sequence

from alembic import op
from sqlalchemy import inspect

revision: str = "d3e5f7a9b1c2"
down_revision: str | Sequence[str] | None = "c2b4d6e8f0a1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _rename_column(table: str, old_name: str, new_name: str) -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    if table not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns(table)}
    if old_name in columns and new_name not in columns:
        op.alter_column(table, old_name, new_column_name=new_name)


def upgrade() -> None:
    _rename_column("game", "guessed_words", "suggested_roles")
    _rename_column("game", "guessing_end", "submission_end")
    _rename_column("settings", "guessing_time", "submission_time")


def downgrade() -> None:
    _rename_column("settings", "submission_time", "guessing_time")
    _rename_column("game", "submission_end", "guessing_end")
    _rename_column("game", "suggested_roles", "guessed_words")
