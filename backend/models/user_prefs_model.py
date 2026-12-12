from secrets import token_urlsafe

from sqlalchemy import Boolean, Column, ForeignKey, Integer, String

from models.database import Base


class UserPrefs(Base):
    __tablename__ = "user_prefs"

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    email_digest = Column(Boolean, nullable=False, default=True)
    email_reminders = Column(Boolean, nullable=False, default=True)
    email_weekly = Column(Boolean, nullable=False, default=True)
    calendar_token = Column(String(43), nullable=False, unique=True, default=lambda: token_urlsafe(32))
    unsubscribe_token = Column(String(43), nullable=False, unique=True, default=lambda: token_urlsafe(32))
    onboarding_step = Column(Integer, nullable=False, default=0, server_default="0")
