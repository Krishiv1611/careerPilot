"""Store structured job facts and their evidence."""

from alembic import op
import sqlalchemy as sa


revision = "20261210_03"
down_revision = "20261210_02"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("jobs", sa.Column("facts", sa.JSON()))


def downgrade():
    op.drop_column("jobs", "facts")
