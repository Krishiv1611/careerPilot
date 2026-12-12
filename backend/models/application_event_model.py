from datetime import UTC, datetime

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from models.database import Base


class ApplicationEvent(Base):
    __tablename__ = "application_events"

    id = Column(Integer, primary_key=True)
    application_id = Column(String, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    kind = Column(String(32), nullable=False)
    from_status = Column(String)
    to_status = Column(String)
    data = Column(JSON, nullable=False, default=dict)
    occurred_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC))

    application = relationship("Application", back_populates="events")

    def legacy_entry(self):
        entry = dict(self.data)
        entry.setdefault("status", self.to_status)
        entry.setdefault("created_at", self.occurred_at.isoformat())
        if self.kind != "status_changed":
            entry.setdefault("event", self.kind)
        return entry
