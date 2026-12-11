"""Give each account an immutable session identity.

Revision ID: 20261209_09
Revises: 20261209_08
"""
from uuid import uuid4

from alembic import op
import sqlalchemy as sa


revision = "20261209_09"
down_revision = "20261209_08"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("session_subject", sa.String(32), nullable=True))
    users = sa.table("users", sa.column("id"), sa.column("session_subject"))
    connection = op.get_bind()
    user_ids = connection.execute(sa.select(users.c.id)).scalars().all()
    if user_ids:
        connection.execute(
            users.update().where(users.c.id == sa.bindparam("user_id")).values(session_subject=sa.bindparam("subject")),
            [{"user_id": user_id, "subject": uuid4().hex} for user_id in user_ids],
        )
    with op.batch_alter_table("users") as batch:
        batch.alter_column("session_subject", existing_type=sa.String(32), nullable=False)
        batch.create_unique_constraint("uq_users_session_subject", ["session_subject"])


def downgrade():
    with op.batch_alter_table("users") as batch:
        batch.drop_constraint("uq_users_session_subject", type_="unique")
        batch.drop_column("session_subject")
