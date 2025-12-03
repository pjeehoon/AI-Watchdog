"""User model."""

from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Boolean
from sqlalchemy.orm import relationship

from app.database import Base


class User(Base):
    """User account for the watchdog service."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)

    # Profile
    name = Column(String(100), nullable=True)

    # Push notification settings
    push_token = Column(String(500), nullable=True)  # Firebase FCM token
    notify_push = Column(Boolean, default=True)

    # Status
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    watches = relationship("Watch", back_populates="user", cascade="all, delete-orphan")
    naver_credential = relationship("NaverCredential", back_populates="user", uselist=False, cascade="all, delete-orphan")
