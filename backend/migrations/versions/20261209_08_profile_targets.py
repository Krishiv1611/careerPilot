"""Add profile targets and normalize existing growth priority keys.

Revision ID: 20261209_08
Revises: 20261209_07
"""
from alembic import op
import sqlalchemy as sa


revision = "20261209_08"
down_revision = "20261209_07"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("candidate_profiles") as batch:
        batch.add_column(sa.Column("graduation_year", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("degree", sa.String(), nullable=True))
        batch.alter_column("target_roles", existing_type=sa.JSON(), server_default="[]")
        batch.alter_column("preferred_locations", existing_type=sa.JSON(), server_default="[]")

    op.add_column("growth_priorities", sa.Column("skill_key", sa.String(), nullable=True))
    priorities = sa.table("growth_priorities", sa.column("id"), sa.column("skill"), sa.column("skill_key"))
    connection = op.get_bind()
    rows = connection.execute(sa.select(priorities.c.id, priorities.c.skill)).all()
    if rows:
        connection.execute(
            priorities.update().where(priorities.c.id == sa.bindparam("row_id")).values(skill_key=sa.bindparam("key")),
            [{"row_id": row.id, "key": row.skill.strip().casefold()} for row in rows],
        )
    with op.batch_alter_table("growth_priorities") as batch:
        batch.alter_column("skill_key", existing_type=sa.String(), nullable=False)


def downgrade():
    op.drop_column("growth_priorities", "skill_key")
    with op.batch_alter_table("candidate_profiles") as batch:
        batch.alter_column("target_roles", existing_type=sa.JSON(), server_default=None)
        batch.alter_column("preferred_locations", existing_type=sa.JSON(), server_default=None)
        batch.drop_column("degree")
        batch.drop_column("graduation_year")
