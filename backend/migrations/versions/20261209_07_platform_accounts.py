"""Persist public platform profiles per CareerPilot account.

Revision ID: 20261209_07
Revises: 20261209_06a
"""
from alembic import op
import sqlalchemy as sa


revision = "20261209_07"
down_revision = "20261209_06a"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "platform_accounts",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("provider", sa.String(), nullable=False),
        sa.Column("handle", sa.String(), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_snapshot", sa.JSON(), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "provider", name="uq_platform_accounts_user_provider"),
    )


def downgrade():
    op.drop_table("platform_accounts")
