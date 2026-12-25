"""Track feed-change investigation handoff state (M47)."""

from alembic import op
import sqlalchemy as sa

revision = "0021_m47_change_investigations"
down_revision = "0020_m47_feed_changes"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "source_article_change_events",
        sa.Column("investigation_checked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "source_article_change_events",
        sa.Column("investigation_conflict_ids", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
    )


def downgrade():
    op.drop_column("source_article_change_events", "investigation_conflict_ids")
    op.drop_column("source_article_change_events", "investigation_checked_at")
