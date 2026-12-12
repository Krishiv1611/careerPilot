"""Persist time zones, email preferences, calendar credentials, and interview dates."""
from alembic import op
import sqlalchemy as sa


revision = "20261210_09"
down_revision = "20261210_08"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("timezone", sa.String(64), nullable=False, server_default="Asia/Kolkata"))
    op.add_column("applications", sa.Column("interview_at", sa.DateTime(timezone=True)))
    op.add_column("applications", sa.Column("recruiter_email", sa.String(254)))
    op.create_table(
        "user_prefs",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("email_digest", sa.Boolean(), nullable=False),
        sa.Column("email_reminders", sa.Boolean(), nullable=False),
        sa.Column("email_weekly", sa.Boolean(), nullable=False),
        sa.Column("calendar_token", sa.String(43), nullable=False, unique=True),
        sa.Column("unsubscribe_token", sa.String(43), nullable=False, unique=True),
    )


def downgrade():
    op.drop_table("user_prefs")
    op.drop_column("applications", "recruiter_email")
    op.drop_column("applications", "interview_at")
    op.drop_column("users", "timezone")
