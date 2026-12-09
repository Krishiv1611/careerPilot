"""Record where each resume version's content came from.

Revision ID: 20261209_03
Revises: 20261209_02
"""
from alembic import op
import sqlalchemy as sa


revision = "20261209_03"
down_revision = "20261209_02"
branch_labels = None
depends_on = None


def upgrade():
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("resume_versions")}
    if "provenance" not in columns:
        op.add_column(
            "resume_versions",
            sa.Column("provenance", sa.String(), nullable=False, server_default="manual"),
        )


def downgrade():
    op.drop_column("resume_versions", "provenance")
