"""Initial database schema baseline.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-14
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Domain tables are introduced with their owning milestones.
    # This baseline makes fresh-database migration deterministic.
    pass


def downgrade() -> None:
    pass
