"""Persist retrieved official-source content and provenance."""
from alembic import op
import sqlalchemy as sa

revision = "0011_official_evidence"
down_revision = "0010_ai_investigation"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("research_evidence", sa.Column("source_content", sa.Text(), nullable=True))
    op.add_column("research_evidence", sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("research_evidence", sa.Column("content_hash", sa.String(64), nullable=True))
    op.add_column("research_evidence", sa.Column("content_type", sa.String(160), nullable=True))
    op.add_column("research_evidence", sa.Column("http_status", sa.Integer(), nullable=True))


def downgrade():
    op.drop_column("research_evidence", "http_status")
    op.drop_column("research_evidence", "content_type")
    op.drop_column("research_evidence", "content_hash")
    op.drop_column("research_evidence", "retrieved_at")
    op.drop_column("research_evidence", "source_content")
