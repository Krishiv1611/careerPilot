from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, String, Text

from models.database import Base


class ApplicationPack(Base):
    __tablename__ = "application_packs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    application_id = Column(String, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, unique=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    resume_version_id = Column(String, ForeignKey("resume_versions.id", ondelete="SET NULL"))
    resume_snapshot = Column(Text, nullable=False)
    job_snapshot = Column(JSON, nullable=False)
    cover_letter = Column(Text, nullable=False, default="")
    screening = Column(JSON, nullable=False, default=list)
    outreach = Column(JSON, nullable=False, default=dict)
    flags = Column(JSON, nullable=False, default=list)
    provenance = Column(String, nullable=False)
    frozen_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC))
    updated_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC))
