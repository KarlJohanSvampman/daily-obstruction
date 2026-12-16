"""Add multi-national publication edition profiles."""
from alembic import op
import sqlalchemy as sa
revision = "0009_publication_edition_profiles"
down_revision = "0008_worker_heartbeats"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("publication_edition_profiles",
        sa.Column("id",sa.Integer(),primary_key=True),
        sa.Column("country_code",sa.String(2),nullable=False),
        sa.Column("country_name",sa.String(120),nullable=False),
        sa.Column("language_code",sa.String(20),nullable=False),
        sa.Column("title",sa.String(200),nullable=False),
        sa.Column("slug",sa.String(80),nullable=False,unique=True),
        sa.Column("timezone",sa.String(80),nullable=False,server_default="Europe/Stockholm"),
        sa.Column("institution_sources",sa.JSON(),nullable=False,server_default=sa.text("'[]'")),
        sa.Column("enabled",sa.Boolean(),nullable=False,server_default=sa.true()),
        sa.Column("is_default",sa.Boolean(),nullable=False,server_default=sa.false()),
        sa.Column("created_at",sa.DateTime(timezone=True),nullable=False),
        sa.Column("updated_at",sa.DateTime(timezone=True),nullable=False))
    op.create_index("ix_publication_edition_profiles_country_code","publication_edition_profiles",["country_code"])

def downgrade():
    op.drop_index("ix_publication_edition_profiles_country_code",table_name="publication_edition_profiles")
    op.drop_table("publication_edition_profiles")
