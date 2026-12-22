"""Persist actual agency and consequence assessments."""
from alembic import op
import sqlalchemy as sa

revision = "0017_agency_consequence_assessments"
down_revision = "0016_research_task_attempts"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "agency_consequence_assessments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conflict_id", sa.Integer(), sa.ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_status", sa.String(length=30), nullable=False),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("institutional_actors.id", ondelete="SET NULL"), nullable=True),
        sa.Column("decision_basis", sa.Text(), nullable=True),
        sa.Column("authority_relationship_id", sa.Integer(), sa.ForeignKey("authority_relationships.id", ondelete="SET NULL"), nullable=True),
        sa.Column("what_changed", sa.Text(), nullable=True),
        sa.Column("practical_consequences", sa.Text(), nullable=True),
        sa.Column("affected_parties", sa.JSON(), nullable=False),
        sa.Column("uncertainty", sa.Text(), nullable=True),
        sa.Column("epistemic_status", sa.String(length=30), nullable=False, server_default="unknown"),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("source_article_id", sa.Integer(), sa.ForeignKey("source_articles.id", ondelete="SET NULL"), nullable=True),
        sa.Column("research_evidence_id", sa.Integer(), sa.ForeignKey("research_evidence.id", ondelete="SET NULL"), nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("source_article_id IS NULL OR research_evidence_id IS NULL", name="ck_agency_assessment_single_source"),
        sa.CheckConstraint("confidence IS NULL OR (confidence >= 0 AND confidence <= 1)", name="ck_agency_assessment_confidence_range"),
    )
    op.create_index("ix_agency_consequence_assessments_conflict_id", "agency_consequence_assessments", ["conflict_id"])
    op.create_index("ix_agency_consequence_assessments_actor_id", "agency_consequence_assessments", ["actor_id"])


def downgrade():
    op.drop_index("ix_agency_consequence_assessments_actor_id", table_name="agency_consequence_assessments")
    op.drop_index("ix_agency_consequence_assessments_conflict_id", table_name="agency_consequence_assessments")
    op.drop_table("agency_consequence_assessments")
