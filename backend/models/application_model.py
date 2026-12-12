# backend/models/application_model.py

from datetime import datetime
from sqlalchemy import Column, String, Text, Float, DateTime, ForeignKey, JSON, Integer
from sqlalchemy.orm import relationship
from .database import Base


class Application(Base):
    __tablename__ = "applications"

    id = Column(String, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    resume_id = Column(String, ForeignKey("resumes.id"), nullable=True)
    resume_version_id = Column(String, ForeignKey("resume_versions.id"), nullable=True, index=True)
    job_id = Column(String, ForeignKey("jobs.id"), nullable=True)

    status = Column(String, nullable=False, default="Saved")
    status_source = Column(String, nullable=False, default="user")
    next_action = Column(Text, nullable=True)
    deadline = Column(DateTime, nullable=True)
    follow_up_at = Column(DateTime, nullable=True)
    interview_at = Column(DateTime(timezone=True))
    recruiter_email = Column(String(254))
    notes = Column(Text, nullable=True)

    overall_fit_score = Column(Float, nullable=True)
    skill_match_score = Column(Float, nullable=True)
    missing_skills = Column(JSON, nullable=True)         # LIST
    fit_explanation = Column(Text, nullable=True)

    ats_score = Column(Float, nullable=True)             # Optional ATS score

    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    resume = relationship("Resume", back_populates="applications")
    job = relationship("Job", back_populates="applications")
    events = relationship("ApplicationEvent", back_populates="application", order_by="ApplicationEvent.id",
                          cascade="all, delete-orphan", lazy="selectin")

    @property
    def timeline(self):
        """Compatibility projection for existing application response clients."""
        return [event.legacy_entry() for event in self.events]
