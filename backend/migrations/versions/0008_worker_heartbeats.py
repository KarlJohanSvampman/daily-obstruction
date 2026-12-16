"""Track background worker liveness and operational status.

Revision ID: 0008_worker_heartbeats
Revises: 0007_editions
"""
from alembic import op
import sqlalchemy as sa

revision = "0008_worker_heartbeats"
down_revision = "0007_editions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "worker_heartbeats",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("worker_name", sa.String(100), nullable=False, unique=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_success_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.Text()),
        sa.Column("cycle_duration_seconds", sa.Float()),
        sa.Column("metrics", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
    )


def downgrade() -> None:
    op.drop_table("worker_heartbeats")
