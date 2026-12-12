"""Store application packs and their export snapshots."""

from alembic import op
import sqlalchemy as sa


revision = "20261210_07"
down_revision = "20261210_06"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "application_packs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("application_id", sa.String(), sa.ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("resume_version_id", sa.String(), sa.ForeignKey("resume_versions.id", ondelete="SET NULL")),
        sa.Column("resume_snapshot", sa.Text(), nullable=False),
        sa.Column("job_snapshot", sa.JSON(), nullable=False),
        sa.Column("cover_letter", sa.Text(), nullable=False),
        sa.Column("screening", sa.JSON(), nullable=False),
        sa.Column("outreach", sa.JSON(), nullable=False),
        sa.Column("flags", sa.JSON(), nullable=False),
        sa.Column("provenance", sa.String(), nullable=False),
        sa.Column("frozen_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_application_packs_user_id", "application_packs", ["user_id"])


def downgrade():
    op.drop_table("application_packs")
