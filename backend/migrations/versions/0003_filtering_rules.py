"""Add explainable global and source-specific article filtering.

Revision ID: 0003_filtering_rules
Revises: 0002_sources_articles
Create Date: 2026-12-15
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_filtering_rules"
down_revision = "0002_sources_articles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "filtering_rules",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("scope", sa.String(12), nullable=False, server_default="global"),
        sa.Column("source_id", sa.Integer(), sa.ForeignKey("sources.id", ondelete="CASCADE")),
        sa.Column("action", sa.String(12), nullable=False),
        sa.Column("match_type", sa.String(12), nullable=False, server_default="keyword"),
        sa.Column("field", sa.String(12), nullable=False, server_default="both"),
        sa.Column("value", sa.String(200), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_filtering_rules_source_id", "filtering_rules", ["source_id"])
    op.add_column("source_articles", sa.Column("filter_status", sa.String(20), nullable=False, server_default="review"))
    op.add_column("source_articles", sa.Column("filter_reasons", sa.JSON(), nullable=False, server_default="[]"))


def downgrade() -> None:
    op.drop_column("source_articles", "filter_reasons")
    op.drop_column("source_articles", "filter_status")
    op.drop_index("ix_filtering_rules_source_id", table_name="filtering_rules")
    op.drop_table("filtering_rules")
