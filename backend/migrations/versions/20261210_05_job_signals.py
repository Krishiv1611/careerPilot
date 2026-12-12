"""Keep factual freshness signals and observed reopenings."""

from alembic import op
import sqlalchemy as sa


revision = "20261210_05"
down_revision = "20261210_04"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("jobs", sa.Column("signals", sa.JSON()))
    op.add_column("jobs", sa.Column("reopened_at", sa.JSON()))


def downgrade():
    op.drop_column("jobs", "reopened_at")
    op.drop_column("jobs", "signals")
