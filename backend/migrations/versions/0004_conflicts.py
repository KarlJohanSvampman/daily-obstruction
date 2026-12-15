"""Add conflict tracking and article associations.

Revision ID: 0004_conflicts
Revises: 0003_filtering_rules
Create Date: 2026-12-15
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_conflicts"
down_revision = "0003_filtering_rules"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "conflicts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "conflict_articles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conflict_id", sa.Integer(), sa.ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("article_id", sa.Integer(), sa.ForeignKey("source_articles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("match_method", sa.String(20), nullable=False, server_default="manual"),
        sa.Column("match_score", sa.Float(), nullable=True),
        sa.Column("linked_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("article_id", name="uq_conflict_article_single_conflict"),
    )
    op.create_index("ix_conflict_articles_conflict_id", "conflict_articles", ["conflict_id"])
    op.create_index("ix_conflict_articles_article_id", "conflict_articles", ["article_id"])


def downgrade() -> None:
    op.drop_index("ix_conflict_articles_article_id", table_name="conflict_articles")
    op.drop_index("ix_conflict_articles_conflict_id", table_name="conflict_articles")
    op.drop_table("conflict_articles")
    op.drop_table("conflicts")
