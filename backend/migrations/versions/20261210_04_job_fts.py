"""Add the generated PostgreSQL search vector and profile work authorization."""
from alembic import op
import sqlalchemy as sa


revision = "20261210_04"
down_revision = "20261210_03"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("candidate_profiles", sa.Column("country", sa.String(120)))
    if op.get_context().dialect.name == "postgresql":
        op.execute("""
            ALTER TABLE jobs ADD COLUMN search_vector tsvector GENERATED ALWAYS AS (
                setweight(to_tsvector('english', coalesce(title, '')), 'A') ||
                setweight(to_tsvector('english', coalesce(description, '')), 'B')
            ) STORED
        """)
        op.execute("CREATE INDEX ix_jobs_search_vector ON jobs USING gin (search_vector)")


def downgrade():
    if op.get_context().dialect.name == "postgresql":
        op.drop_index("ix_jobs_search_vector", table_name="jobs")
        op.drop_column("jobs", "search_vector")
    op.drop_column("candidate_profiles", "country")
