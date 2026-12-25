"""Persist detected revisions to previously ingested RSS items (M47)."""

from alembic import op
import sqlalchemy as sa

revision = "0020_m47_feed_changes"
down_revision = "0019_m44_reassess"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "source_article_change_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source_article_id", sa.Integer(), sa.ForeignKey("source_articles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_id", sa.Integer(), sa.ForeignKey("sources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("change_type", sa.String(length=30), nullable=False),
        sa.Column("changed_fields", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("before", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("after", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("previous_hash", sa.String(length=64), nullable=True),
        sa.Column("current_hash", sa.String(length=64), nullable=True),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_source_article_change_events_source_article_id", "source_article_change_events", ["source_article_id"])
    op.create_index("ix_source_article_change_events_source_id", "source_article_change_events", ["source_id"])
    op.create_index("ix_source_article_change_events_detected_at", "source_article_change_events", ["detected_at"])


def downgrade():
    op.drop_index("ix_source_article_change_events_detected_at", table_name="source_article_change_events")
    op.drop_index("ix_source_article_change_events_source_id", table_name="source_article_change_events")
    op.drop_index("ix_source_article_change_events_source_article_id", table_name="source_article_change_events")
    op.drop_table("source_article_change_events")
