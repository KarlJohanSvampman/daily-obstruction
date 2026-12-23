"""Add immutable methodology snapshots and reassessment lineage."""

from alembic import op
import sqlalchemy as sa

revision = "0019_m44_reassess"
down_revision = "0018_m40_assess_snap"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("newsworthiness_assessments", sa.Column(
        "methodology_snapshot", sa.JSON(), nullable=False, server_default=sa.text("'{}'"),
    ))
    op.add_column("newsworthiness_assessments", sa.Column(
        "reassessment_of_id", sa.Integer(),
        sa.ForeignKey("newsworthiness_assessments.id", ondelete="SET NULL"), nullable=True,
    ))
    op.add_column("newsworthiness_assessments", sa.Column("reassessment_reason", sa.Text(), nullable=True))
    op.create_index(
        "ix_newsworthiness_assessments_reassessment_of_id",
        "newsworthiness_assessments",
        ["reassessment_of_id"],
    )

    connection = op.get_bind()
    rows = connection.execute(sa.text(
        "SELECT id, methodology_version FROM newsworthiness_assessments"
    )).fetchall()
    weights = {
        "impact": 0.25, "scale": 0.20, "severity": 0.15,
        "duration": 0.10, "proximity": 0.10, "public_interest": 0.20,
    }
    table = sa.table(
        "newsworthiness_assessments",
        sa.column("id", sa.Integer()),
        sa.column("methodology_snapshot", sa.JSON()),
    )
    for row in rows:
        if row.methodology_version == "m40-v1":
            description = "Original weighted newsworthiness rubric; evidence quality is confidence only."
        else:
            description = "Historical methodology snapshot backfilled by M44; original score and rationale are unchanged."
        snapshot = {
            "version": row.methodology_version,
            "description": description,
            "weights": weights,
            "dimension_scale": {"minimum": 1, "maximum": 5},
            "score_scale": {"minimum": 0, "maximum": 100},
            "evidence_quality_role": "confidence_only_not_part_of_score",
        }
        connection.execute(
            table.update().where(table.c.id == row.id).values(methodology_snapshot=snapshot)
        )


def downgrade():
    op.drop_index(
        "ix_newsworthiness_assessments_reassessment_of_id",
        table_name="newsworthiness_assessments",
    )
    op.drop_column("newsworthiness_assessments", "reassessment_reason")
    op.drop_column("newsworthiness_assessments", "reassessment_of_id")
    op.drop_column("newsworthiness_assessments", "methodology_snapshot")
