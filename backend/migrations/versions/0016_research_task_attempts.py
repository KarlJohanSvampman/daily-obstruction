"""Persist task-level institutional research outcomes."""
from alembic import op
import sqlalchemy as sa

revision = "0016_research_task_attempts"
down_revision = "0015_authority_relationships"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "research_task_attempts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conflict_id", sa.Integer(), sa.ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("job_id", sa.Integer(), sa.ForeignKey("investigation_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("profile_id", sa.Integer(), sa.ForeignKey("publication_edition_profiles.id", ondelete="SET NULL"), nullable=True),
        sa.Column("task_index", sa.Integer(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("why_it_matters", sa.Text(), nullable=True),
        sa.Column("source_type", sa.String(length=40), nullable=False, server_default="other"),
        sa.Column("search_terms", sa.JSON(), nullable=False),
        sa.Column("institution_name", sa.String(length=200), nullable=True),
        sa.Column("source_url", sa.String(length=2048), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("evidence_id", sa.Integer(), sa.ForeignKey("research_evidence.id", ondelete="SET NULL"), nullable=True),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("attempted_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("job_id", "task_index", "institution_name", name="uq_research_task_attempt_target"),
    )
    op.create_index("ix_research_task_attempts_conflict_id", "research_task_attempts", ["conflict_id"])
    op.create_index("ix_research_task_attempts_job_id", "research_task_attempts", ["job_id"])
    op.create_index("ix_research_task_attempts_profile_id", "research_task_attempts", ["profile_id"])


def downgrade():
    op.drop_index("ix_research_task_attempts_profile_id", table_name="research_task_attempts")
    op.drop_index("ix_research_task_attempts_job_id", table_name="research_task_attempts")
    op.drop_index("ix_research_task_attempts_conflict_id", table_name="research_task_attempts")
    op.drop_table("research_task_attempts")
