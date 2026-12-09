"""Close drift between ORM models and migrations.

Adds columns that models declared but no migration created:
applications.resume_version_id (+FK, index), growth_priorities.blueprint_title,
match_results.hard_blockers/preferred_gaps/ats_score/ats_diagnostic.
Guarded so databases built with create_all() are upgraded safely.

Revision ID: 20261209_01
Revises: 20260809_01
"""
from alembic import op
import sqlalchemy as sa


revision = "20261209_01"
down_revision = "20260809_01"
branch_labels = None
depends_on = None


def _columns(table):
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table)}


def _indexes(table):
    return {index["name"] for index in sa.inspect(op.get_bind()).get_indexes(table)}


def upgrade():
    if "resume_version_id" not in _columns("applications"):
        with op.batch_alter_table("applications") as batch:
            batch.add_column(sa.Column("resume_version_id", sa.String(), nullable=True))
            batch.create_foreign_key(
                "fk_applications_resume_version_id",
                "resume_versions",
                ["resume_version_id"],
                ["id"],
            )
    if "ix_applications_resume_version_id" not in _indexes("applications"):
        op.create_index(
            "ix_applications_resume_version_id", "applications", ["resume_version_id"]
        )

    if "blueprint_title" not in _columns("growth_priorities"):
        op.add_column("growth_priorities", sa.Column("blueprint_title", sa.String(), nullable=True))

    match_columns = _columns("match_results")
    with op.batch_alter_table("match_results") as batch:
        if "hard_blockers" not in match_columns:
            batch.add_column(
                sa.Column("hard_blockers", sa.JSON(), nullable=False, server_default="[]")
            )
        if "preferred_gaps" not in match_columns:
            batch.add_column(
                sa.Column("preferred_gaps", sa.JSON(), nullable=False, server_default="[]")
            )
        if "ats_score" not in match_columns:
            batch.add_column(sa.Column("ats_score", sa.Float(), nullable=True))
        if "ats_diagnostic" not in match_columns:
            batch.add_column(sa.Column("ats_diagnostic", sa.JSON(), nullable=True))


def downgrade():
    with op.batch_alter_table("match_results") as batch:
        batch.drop_column("ats_diagnostic")
        batch.drop_column("ats_score")
        batch.drop_column("preferred_gaps")
        batch.drop_column("hard_blockers")
    op.drop_column("growth_priorities", "blueprint_title")
    op.drop_index("ix_applications_resume_version_id", table_name="applications")
    with op.batch_alter_table("applications") as batch:
        batch.drop_constraint("fk_applications_resume_version_id", type_="foreignkey")
        batch.drop_column("resume_version_id")
