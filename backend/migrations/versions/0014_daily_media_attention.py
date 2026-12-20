"""Persist daily media attention snapshots."""
from alembic import op
import sqlalchemy as sa

revision = "0014_daily_media_attention"
down_revision = "0013_conflict_developments"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "daily_media_attention_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conflict_id", sa.Integer(), sa.ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("snapshot_date", sa.Date(), nullable=False),
        sa.Column("article_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("unique_outlet_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("repeated_article_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("confirmed_development_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("proposed_development_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("conflict_id", "snapshot_date", name="uq_daily_media_attention_conflict_day"),
    )
    op.create_index("ix_daily_media_attention_conflict_id", "daily_media_attention_snapshots", ["conflict_id"])
    op.create_index("ix_daily_media_attention_snapshot_date", "daily_media_attention_snapshots", ["snapshot_date"])


def downgrade():
    op.drop_index("ix_daily_media_attention_snapshot_date", table_name="daily_media_attention_snapshots")
    op.drop_index("ix_daily_media_attention_conflict_id", table_name="daily_media_attention_snapshots")
    op.drop_table("daily_media_attention_snapshots")
