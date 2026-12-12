from uuid import uuid4

from sqlalchemy import Boolean, Column, DateTime, Integer, String, UniqueConstraint

from models.database import Base


class Company(Base):
    __tablename__ = "companies"
    __table_args__ = (UniqueConstraint("provider", "board_slug", name="uq_companies_provider_board"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    name = Column(String, nullable=False)
    provider = Column(String(32), nullable=False)
    board_slug = Column(String(120), nullable=False)
    website = Column(String)
    country_focus = Column(String(6), nullable=False, default="GLOBAL")
    active = Column(Boolean, nullable=False, default=False)
    first_synced_at = Column(DateTime(timezone=True))
    last_synced_at = Column(DateTime(timezone=True))
    last_status = Column(String(16))
    consecutive_failures = Column(Integer, nullable=False, default=0)
