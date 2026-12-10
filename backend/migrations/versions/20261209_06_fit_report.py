"""Key match results by user, resume reference, and job.

Revision ID: 20261209_06
Revises: 20261209_05a
"""
from alembic import op
import sqlalchemy as sa


revision = "20261209_06"
down_revision = "20261209_05a"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("match_results", sa.Column("resume_version_key", sa.String(), nullable=True))
    op.add_column("match_results", sa.Column("report_version", sa.Integer(), server_default="0", nullable=False))
    op.execute("UPDATE match_results SET resume_version_key = 'resume:' || resume_id")
    # Preserve older match rows for export. Only the latest legacy row in each
    # group keeps the canonical key and can be refreshed as a Fit Report.
    op.execute("""
        UPDATE match_results SET resume_version_key = 'legacy:' || id WHERE id IN (
            SELECT id FROM (
                SELECT id, ROW_NUMBER() OVER (
                    PARTITION BY user_id, resume_version_key, job_id
                    ORDER BY created_at DESC NULLS LAST, id DESC
                ) AS position
                FROM match_results
            ) AS ranked WHERE position > 1
        )
    """)
    with op.batch_alter_table("match_results") as batch:
        batch.alter_column("resume_version_key", existing_type=sa.String(), nullable=False)
        batch.alter_column("ats_score", new_column_name="resume_check_score", existing_type=sa.Float())
        batch.alter_column("ats_diagnostic", new_column_name="resume_checks", existing_type=sa.JSON())
        batch.create_unique_constraint("uq_match_results_fit_key", ["user_id", "resume_version_key", "job_id"])


def downgrade():
    with op.batch_alter_table("match_results") as batch:
        batch.drop_constraint("uq_match_results_fit_key", type_="unique")
        batch.alter_column("resume_check_score", new_column_name="ats_score", existing_type=sa.Float())
        batch.alter_column("resume_checks", new_column_name="ats_diagnostic", existing_type=sa.JSON())
        batch.drop_column("report_version")
        batch.drop_column("resume_version_key")
