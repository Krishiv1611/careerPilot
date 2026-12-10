from sqlalchemy import Column, DateTime, ForeignKey, Integer, JSON, String, UniqueConstraint

from .database import Base


class PlatformAccount(Base):
    __tablename__ = "platform_accounts"
    __table_args__ = (UniqueConstraint("user_id", "provider", name="uq_platform_accounts_user_provider"),)

    id = Column(String, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    provider = Column(String, nullable=False)
    handle = Column(String, nullable=False)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    last_snapshot = Column(JSON, nullable=False)
    fetched_at = Column(DateTime(timezone=True), nullable=False)
