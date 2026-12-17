"""Add queued AI investigation jobs and persisted analysis results."""
from alembic import op
import sqlalchemy as sa

revision = "0010_ai_investigation"
down_revision = "0009_national_editions"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "investigation_jobs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conflict_id", sa.Integer(), sa.ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("profile_id", sa.Integer(), sa.ForeignKey("publication_edition_profiles.id", ondelete="SET NULL"), nullable=True),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="queued"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("input_snapshot", sa.JSON(), nullable=False),
        sa.Column("result", sa.JSON(), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("conflict_id", "profile_id", "request_hash", name="uq_investigation_request"),
    )
    op.create_index("ix_investigation_jobs_conflict_id", "investigation_jobs", ["conflict_id"])
    op.create_index("ix_investigation_jobs_profile_id", "investigation_jobs", ["profile_id"])
    op.create_index("ix_investigation_jobs_status", "investigation_jobs", ["status"])


def downgrade():
    op.drop_index("ix_investigation_jobs_status", table_name="investigation_jobs")
    op.drop_index("ix_investigation_jobs_profile_id", table_name="investigation_jobs")
    op.drop_index("ix_investigation_jobs_conflict_id", table_name="investigation_jobs")
    op.drop_table("investigation_jobs")
