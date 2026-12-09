"""Store the parsed resume structure (sections and line ids).

Revision ID: 20261209_04
Revises: 20261209_03
"""
from alembic import op
import sqlalchemy as sa


revision = "20261209_04"
down_revision = "20261209_03"
branch_labels = None
depends_on = None


def upgrade():
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("resumes")}
    if "structure" not in columns:
        op.add_column("resumes", sa.Column("structure", sa.JSON(), nullable=True))


def downgrade():
    op.drop_column("resumes", "structure")
