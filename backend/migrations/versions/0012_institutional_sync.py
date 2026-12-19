"""Track automatic institutional source refresh attempts."""
from alembic import op
import sqlalchemy as sa

revision = "0012_inst_source_sync"
down_revision = "0011_official_evidence"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "institutional_source_syncs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conflict_id", sa.Integer(), sa.ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("profile_id", sa.Integer(), sa.ForeignKey("publication_edition_profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_name", sa.String(length=200), nullable=False),
        sa.Column("source_url", sa.String(length=2048), nullable=False),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_content_hash", sa.String(length=64), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("conflict_id", "profile_id", "source_url", name="uq_inst_sync_conflict_profile_url"),
    )
    op.create_index("ix_institutional_source_syncs_conflict_id", "institutional_source_syncs", ["conflict_id"])
    op.create_index("ix_institutional_source_syncs_profile_id", "institutional_source_syncs", ["profile_id"])


def downgrade():
    op.drop_index("ix_institutional_source_syncs_profile_id", table_name="institutional_source_syncs")
    op.drop_index("ix_institutional_source_syncs_conflict_id", table_name="institutional_source_syncs")
    op.drop_table("institutional_source_syncs")
