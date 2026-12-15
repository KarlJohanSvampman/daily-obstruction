"""Persist generated daily and weekly publication editions.

Revision ID: 0007_editions
Revises: 0006_story_drafts
"""
from alembic import op
import sqlalchemy as sa

revision = "0007_editions"
down_revision = "0006_story_drafts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "editions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("edition_type", sa.String(12), nullable=False),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("edition_type", "period_start", name="uq_edition_type_period_start"),
    )
    op.create_index("ix_editions_edition_type", "editions", ["edition_type"])
    op.create_index("ix_editions_status", "editions", ["status"])


def downgrade() -> None:
    op.drop_index("ix_editions_status", table_name="editions")
    op.drop_index("ix_editions_edition_type", table_name="editions")
    op.drop_table("editions")
