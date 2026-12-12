"""Track onboarding completion and the wizard step a user reached."""
from alembic import op
import sqlalchemy as sa


revision = "20261210_10"
down_revision = "20261210_09"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("onboarded_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("user_prefs", sa.Column("onboarding_step", sa.Integer(), nullable=False, server_default="0"))
    # Accounts that existed before the wizard already have a workspace; don't send them through it.
    op.execute(sa.text("UPDATE users SET onboarded_at = COALESCE(created_at, CURRENT_TIMESTAMP)"))


def downgrade():
    op.drop_column("user_prefs", "onboarding_step")
    op.drop_column("users", "onboarded_at")
