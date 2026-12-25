"""Track feed-change conflict-development extraction handoffs (M47)."""

from alembic import op
import sqlalchemy as sa

revision = "0022_m47_change_development_extraction"
down_revision = "0021_m47_change_investigations"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "source_article_change_events",
        sa.Column("development_checked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "source_article_change_events",
        sa.Column("development_conflict_ids", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
    )


def downgrade():
    op.drop_column("source_article_change_events", "development_conflict_ids")
    op.drop_column("source_article_change_events", "development_checked_at")
