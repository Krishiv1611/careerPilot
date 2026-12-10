"""Store factual posting checks with each ingested job.

Revision ID: 20261209_05a
Revises: 20261209_05
"""
from alembic import op
import sqlalchemy as sa


revision = "20261209_05a"
down_revision = "20261209_05"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("jobs", sa.Column("job_health", sa.JSON(), nullable=True))


def downgrade():
    op.drop_column("jobs", "job_health")
