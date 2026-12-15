"""Add conflict research, parties, evidence and assessment history.

Revision ID: 0005_research
Revises: 0004_conflicts
Create Date: 2026-12-15
"""
from alembic import op
import sqlalchemy as sa

revision = "0005_research"
down_revision = "0004_conflicts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "conflict_research_profiles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conflict_id", sa.Integer(), sa.ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("overview", sa.Text(), nullable=True),
        sa.Column("history", sa.Text(), nullable=True),
        sa.Column("geographic_context", sa.Text(), nullable=True),
        sa.Column("social_context", sa.Text(), nullable=True),
        sa.Column("affected_population", sa.Text(), nullable=True),
        sa.Column("open_questions", sa.Text(), nullable=True),
        sa.Column("research_status", sa.String(20), nullable=False, server_default="in_progress"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_conflict_research_profiles_conflict_id", "conflict_research_profiles", ["conflict_id"])
    op.create_table(
        "conflict_parties",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conflict_id", sa.Integer(), sa.ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(250), nullable=False),
        sa.Column("party_type", sa.String(40), nullable=False, server_default="organisation"),
        sa.Column("role", sa.Text(), nullable=True),
        sa.Column("position", sa.Text(), nullable=True),
        sa.Column("interests", sa.Text(), nullable=True),
        sa.Column("resources_and_constraints", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_conflict_parties_conflict_id", "conflict_parties", ["conflict_id"])
    op.create_table(
        "research_evidence",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conflict_id", sa.Integer(), sa.ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category", sa.String(40), nullable=False, server_default="background"),
        sa.Column("claim", sa.Text(), nullable=False),
        sa.Column("source_title", sa.String(500), nullable=False),
        sa.Column("source_url", sa.String(2048), nullable=False),
        sa.Column("publisher", sa.String(250), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reliability", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("limitations", sa.Text(), nullable=True),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_research_evidence_conflict_id", "research_evidence", ["conflict_id"])
    op.create_table(
        "newsworthiness_assessments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conflict_id", sa.Integer(), sa.ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("impact", sa.Integer(), nullable=False),
        sa.Column("scale", sa.Integer(), nullable=False),
        sa.Column("severity", sa.Integer(), nullable=False),
        sa.Column("duration", sa.Integer(), nullable=False),
        sa.Column("proximity", sa.Integer(), nullable=False),
        sa.Column("public_interest", sa.Integer(), nullable=False),
        sa.Column("evidence_quality", sa.Integer(), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("assessed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_newsworthiness_assessments_conflict_id", "newsworthiness_assessments", ["conflict_id"])


def downgrade() -> None:
    op.drop_index("ix_newsworthiness_assessments_conflict_id", table_name="newsworthiness_assessments")
    op.drop_table("newsworthiness_assessments")
    op.drop_index("ix_research_evidence_conflict_id", table_name="research_evidence")
    op.drop_table("research_evidence")
    op.drop_index("ix_conflict_parties_conflict_id", table_name="conflict_parties")
    op.drop_table("conflict_parties")
    op.drop_index("ix_conflict_research_profiles_conflict_id", table_name="conflict_research_profiles")
    op.drop_table("conflict_research_profiles")
