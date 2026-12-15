"""Add RSS sources and deduplicated source articles.

Revision ID: 0002_sources_articles
Revises: 0001_initial_schema
Create Date: 2026-12-14
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_sources_articles"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sources",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("feed_url", sa.String(2048), nullable=False, unique=True),
        sa.Column("publisher", sa.String(200)),
        sa.Column("language", sa.String(12), nullable=False, server_default="en"),
        sa.Column("category", sa.String(80)),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("polling_interval_minutes", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("last_fetched_at", sa.DateTime(timezone=True)),
        sa.Column("last_success_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "source_articles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source_id", sa.Integer(), sa.ForeignKey("sources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(1000), nullable=False),
        sa.Column("canonical_url", sa.String(2048), nullable=False),
        sa.Column("author", sa.String(300)),
        sa.Column("summary", sa.Text()),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("content_hash", sa.String(64)),
        sa.UniqueConstraint("source_id", "canonical_url", name="uq_source_article_url"),
    )
    op.create_index("ix_source_articles_source_id", "source_articles", ["source_id"])


def downgrade() -> None:
    op.drop_index("ix_source_articles_source_id", table_name="source_articles")
    op.drop_table("source_articles")
    op.drop_table("sources")
