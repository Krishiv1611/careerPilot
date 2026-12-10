"""Distinguish OAuth-verified GitHub connections from legacy links.

Revision ID: 20261209_06a
Revises: 20261209_06
"""
from alembic import op
import sqlalchemy as sa


revision = "20261209_06a"
down_revision = "20261209_06"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("github_connections", sa.Column("oauth_verified_at", sa.DateTime(timezone=True), nullable=True))


def downgrade():
    op.drop_column("github_connections", "oauth_verified_at")
