"""Add conflict-linked story drafts, source references and immutable revisions.

Revision ID: 0006_story_drafts
Revises: 0005_research
"""
from alembic import op
import sqlalchemy as sa

revision = "0006_story_drafts"
down_revision = "0005_research"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "stories",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conflict_id", sa.Integer(), sa.ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("headline", sa.String(500), nullable=False),
        sa.Column("dek", sa.Text()),
        sa.Column("editorial_angle", sa.Text()),
        sa.Column("body_markdown", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("author_name", sa.String(200)),
        sa.Column("reviewer_name", sa.String(200)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("submitted_at", sa.DateTime(timezone=True)),
        sa.Column("approved_at", sa.DateTime(timezone=True)),
        sa.Column("published_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_stories_conflict_id", "stories", ["conflict_id"])
    op.create_index("ix_stories_status", "stories", ["status"])
    op.create_table(
        "story_sources",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("story_id", sa.Integer(), sa.ForeignKey("stories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_article_id", sa.Integer(), sa.ForeignKey("source_articles.id", ondelete="SET NULL")),
        sa.Column("research_evidence_id", sa.Integer(), sa.ForeignKey("research_evidence.id", ondelete="SET NULL")),
        sa.Column("source_label", sa.String(500), nullable=False),
        sa.Column("source_url", sa.String(2048), nullable=False),
        sa.Column("publisher", sa.String(250)),
        sa.Column("usage_type", sa.String(20), nullable=False, server_default="context"),
        sa.Column("note", sa.Text()),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("(source_article_id IS NOT NULL AND research_evidence_id IS NULL) OR (source_article_id IS NULL AND research_evidence_id IS NOT NULL)", name="ck_story_source_exactly_one_reference"),
    )
    op.create_index("ix_story_sources_story_id", "story_sources", ["story_id"])
    op.create_table(
        "story_revisions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("story_id", sa.Integer(), sa.ForeignKey("stories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.Column("changed_by", sa.String(200)),
        sa.Column("change_note", sa.String(1000)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("story_id", "revision_number", name="uq_story_revision_number"),
    )
    op.create_index("ix_story_revisions_story_id", "story_revisions", ["story_id"])


def downgrade() -> None:
    op.drop_index("ix_story_revisions_story_id", table_name="story_revisions")
    op.drop_table("story_revisions")
    op.drop_index("ix_story_sources_story_id", table_name="story_sources")
    op.drop_table("story_sources")
    op.drop_index("ix_stories_status", table_name="stories")
    op.drop_index("ix_stories_conflict_id", table_name="stories")
    op.drop_table("stories")
