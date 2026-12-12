"""Track employer boards, sources, and posting lifecycle."""

from alembic import op
import sqlalchemy as sa


revision = "20261210_02"
down_revision = "20261210_01"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "companies",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("board_slug", sa.String(120), nullable=False),
        sa.Column("website", sa.String()),
        sa.Column("country_focus", sa.String(6), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("first_synced_at", sa.DateTime(timezone=True)),
        sa.Column("last_synced_at", sa.DateTime(timezone=True)),
        sa.Column("last_status", sa.String(16)),
        sa.Column("consecutive_failures", sa.Integer(), nullable=False),
        sa.UniqueConstraint("provider", "board_slug", name="uq_companies_provider_board"),
    )
    with op.batch_alter_table("jobs") as batch:
        batch.add_column(sa.Column("company_id", sa.String(36)))
        for name, datatype in (
            ("provider", sa.String(32)), ("provider_job_id", sa.String()),
            ("fingerprint", sa.String(40)), ("first_seen_at", sa.DateTime(timezone=True)),
            ("last_seen_at", sa.DateTime(timezone=True)), ("closed_at", sa.DateTime(timezone=True)),
            ("is_remote", sa.Boolean()), ("posted_at", sa.DateTime(timezone=True)),
        ):
            batch.add_column(sa.Column(name, datatype))
        batch.create_foreign_key("fk_jobs_company_id", "companies", ["company_id"], ["id"], ondelete="SET NULL")
        batch.create_unique_constraint("uq_jobs_provider_posting", ["provider", "provider_job_id"])
        batch.create_index("ix_jobs_company_id", ["company_id"])
        batch.create_index("ix_jobs_fingerprint", ["fingerprint"])
    op.create_table(
        "job_sources",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("job_id", sa.String(), sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("company_id", sa.String(36), sa.ForeignKey("companies.id", ondelete="SET NULL")),
        sa.Column("provider_job_id", sa.String()),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("url", sa.String(), nullable=False),
        sa.Column("seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True)),
        sa.Column("provider_data", sa.JSON()),
        sa.UniqueConstraint("job_id", "source", "url", name="uq_job_sources_job_source_url"),
        sa.UniqueConstraint("company_id", "provider_job_id", name="uq_job_sources_board_posting"),
    )
    op.create_index("ix_job_sources_job_id", "job_sources", ["job_id"])


def downgrade():
    op.drop_table("job_sources")
    with op.batch_alter_table("jobs") as batch:
        batch.drop_index("ix_jobs_fingerprint")
        batch.drop_index("ix_jobs_company_id")
        batch.drop_constraint("uq_jobs_provider_posting", type_="unique")
        batch.drop_constraint("fk_jobs_company_id", type_="foreignkey")
        for name in ("posted_at", "is_remote", "closed_at", "last_seen_at", "first_seen_at",
                     "fingerprint", "provider_job_id", "provider", "company_id"):
            batch.drop_column(name)
    op.drop_table("companies")
