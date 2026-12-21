"""Add conflict-scoped institutional actors and authority relationships."""
from alembic import op
import sqlalchemy as sa

revision = "0015_authority_relationships"
down_revision = "0014_daily_media_attention"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "institutional_actors",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conflict_id", sa.Integer(), sa.ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=250), nullable=False),
        sa.Column("actor_type", sa.String(length=40), nullable=False, server_default="organisation"),
        sa.Column("role", sa.Text(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("jurisdiction", sa.String(length=250), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("conflict_id", "name", name="uq_conflict_institutional_actor_name"),
    )
    op.create_index("ix_institutional_actors_conflict_id", "institutional_actors", ["conflict_id"])

    op.create_table(
        "authority_relationships",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conflict_id", sa.Integer(), sa.ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_actor_id", sa.Integer(), sa.ForeignKey("institutional_actors.id", ondelete="CASCADE"), nullable=False),
        sa.Column("target_actor_id", sa.Integer(), sa.ForeignKey("institutional_actors.id", ondelete="CASCADE"), nullable=False),
        sa.Column("relationship_type", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="unknown"),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("legal_basis", sa.Text(), nullable=True),
        sa.Column("jurisdiction", sa.String(length=250), nullable=True),
        sa.Column("scope", sa.Text(), nullable=True),
        sa.Column("limitations", sa.Text(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("valid_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_article_id", sa.Integer(), sa.ForeignKey("source_articles.id", ondelete="SET NULL"), nullable=True),
        sa.Column("research_evidence_id", sa.Integer(), sa.ForeignKey("research_evidence.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("source_actor_id != target_actor_id", name="ck_authority_relationship_distinct_actors"),
        sa.CheckConstraint("source_article_id IS NULL OR research_evidence_id IS NULL", name="ck_authority_relationship_single_evidence_reference"),
        sa.CheckConstraint("confidence IS NULL OR (confidence >= 0 AND confidence <= 1)", name="ck_authority_relationship_confidence_range"),
    )
    op.create_index("ix_authority_relationships_conflict_id", "authority_relationships", ["conflict_id"])
    op.create_index("ix_authority_relationships_source_actor_id", "authority_relationships", ["source_actor_id"])
    op.create_index("ix_authority_relationships_target_actor_id", "authority_relationships", ["target_actor_id"])


def downgrade():
    op.drop_index("ix_authority_relationships_target_actor_id", table_name="authority_relationships")
    op.drop_index("ix_authority_relationships_source_actor_id", table_name="authority_relationships")
    op.drop_index("ix_authority_relationships_conflict_id", table_name="authority_relationships")
    op.drop_table("authority_relationships")
    op.drop_index("ix_institutional_actors_conflict_id", table_name="institutional_actors")
    op.drop_table("institutional_actors")
