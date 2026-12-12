
from uuid import uuid4

from sqlalchemy import Column, Integer, String, DateTime, UniqueConstraint
from sqlalchemy.sql import func
from .database import Base

class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("session_subject", name="uq_users_session_subject"),)

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    full_name = Column(String, nullable=True)
    hashed_password = Column(String, nullable=False)
    email_verified_at = Column(DateTime(timezone=True), nullable=True)
    timezone = Column(String(64), nullable=False, default="Asia/Kolkata", server_default="Asia/Kolkata")
    token_version = Column(Integer, nullable=False, default=0, server_default="0")
    session_subject = Column(String(32), nullable=False, default=lambda: uuid4().hex)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    onboarded_at = Column(DateTime(timezone=True), nullable=True)
