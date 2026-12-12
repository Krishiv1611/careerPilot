from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, String, UniqueConstraint

from models.database import Base


class JobSource(Base):
    __tablename__ = "job_sources"
    __table_args__ = (
        UniqueConstraint("job_id", "source", "url", name="uq_job_sources_job_source_url"),
        UniqueConstraint("company_id", "provider_job_id", name="uq_job_sources_board_posting"),
    )

    id = Column(Integer, primary_key=True)
    job_id = Column(String, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    company_id = Column(String(36), ForeignKey("companies.id", ondelete="SET NULL"))
    provider_job_id = Column(String)
    source = Column(String(32), nullable=False)
    url = Column(String, nullable=False)
    seen_at = Column(DateTime(timezone=True), nullable=False)
    closed_at = Column(DateTime(timezone=True))
    provider_data = Column(JSON)
