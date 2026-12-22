"""Add M40 methodology and agency evidence snapshots to newsworthiness assessments."""

from alembic import op
import sqlalchemy as sa

revision = "0018_m40_assess_snap"
down_revision = "0017_agency_consq"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("newsworthiness_assessments", sa.Column(
        "methodology_version", sa.String(length=40), nullable=False,
        server_default="legacy-v0",
    ))
    op.add_column("newsworthiness_assessments", sa.Column(
        "agency_assessment_ids", sa.JSON(), nullable=False, server_default="[]",
    ))


def downgrade():
    op.drop_column("newsworthiness_assessments", "agency_assessment_ids")
    op.drop_column("newsworthiness_assessments", "methodology_version")
