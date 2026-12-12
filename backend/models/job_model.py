# backend/models/job_model.py

from sqlalchemy import Boolean, Column, ForeignKey, String, Text, Date, DateTime, JSON, UniqueConstraint
from sqlalchemy.orm import relationship
from .database import Base


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (UniqueConstraint("provider", "provider_job_id", name="uq_jobs_provider_posting"),)

    id = Column(String, primary_key=True, index=True)

    title = Column(String, nullable=False)
    company = Column(String, nullable=False)
    location = Column(String, nullable=True)

    employment_type = Column(String, nullable=True)
    experience_level = Column(String, nullable=True)

    skills = Column(JSON, nullable=True)         # LIST
    description = Column(Text, nullable=True)
    job_health = Column(JSON, nullable=True)

    salary_range = Column(String, nullable=True)
    url = Column(String, nullable=True)
    posted_date = Column(Date, nullable=True)
    source = Column(String, nullable=True) # e.g. "Google Jobs", "Tavily", "Internal"
    verification_status = Column(String, nullable=False, default="stored")
    fetched_at = Column(DateTime(timezone=True), nullable=True)
    company_id = Column(String(36), ForeignKey("companies.id", ondelete="SET NULL"), index=True)
    provider = Column(String(32))
    provider_job_id = Column(String)
    fingerprint = Column(String(40), index=True)
    first_seen_at = Column(DateTime(timezone=True))
    last_seen_at = Column(DateTime(timezone=True))
    closed_at = Column(DateTime(timezone=True))
    is_remote = Column(Boolean)
    posted_at = Column(DateTime(timezone=True))
    facts = Column(JSON)
    signals = Column(JSON)
    reopened_at = Column(JSON)

    # Relationship (job → applications)
    applications = relationship("Application", back_populates="job")





