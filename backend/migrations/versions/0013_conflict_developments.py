"""Add source-linked conflict developments."""
from alembic import op
import sqlalchemy as sa

revision = "0013_conflict_developments"
down_revision = "0012_inst_source_sync"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "conflict_developments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conflict_id", sa.Integer(), sa.ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("development_type", sa.String(length=30), nullable=False, server_default="other"),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="proposed"),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("conflict_id", "title", "occurred_at", name="uq_conflict_development_event"),
    )
    op.create_index("ix_conflict_developments_conflict_id", "conflict_developments", ["conflict_id"])
    op.create_table(
        "development_articles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("development_id", sa.Integer(), sa.ForeignKey("conflict_developments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("article_id", sa.Integer(), sa.ForeignKey("source_articles.id", ondelete="CASCADE"), nullable=False),
        sa.UniqueConstraint("development_id", "article_id", name="uq_development_article"),
    )
    op.create_index("ix_development_articles_development_id", "development_articles", ["development_id"])
    op.create_index("ix_development_articles_article_id", "development_articles", ["article_id"])


def downgrade():
    op.drop_index("ix_development_articles_article_id", table_name="development_articles")
    op.drop_index("ix_development_articles_development_id", table_name="development_articles")
    op.drop_table("development_articles")
    op.drop_index("ix_conflict_developments_conflict_id", table_name="conflict_developments")
    op.drop_table("conflict_developments")
