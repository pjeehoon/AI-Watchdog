"""Naver booking business discovery models."""

from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Boolean, Index
from app.database import Base


class NaverBusiness(Base):
    """Tracked Naver booking business IDs."""

    __tablename__ = "naver_businesses"

    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, unique=True, nullable=False, index=True)

    # Discovery result
    is_searched = Column(Boolean, default=False)
    is_valid = Column(Boolean, nullable=True)  # True if page exists, False if 404
    is_tennis = Column(Boolean, nullable=True)  # True if tennis court

    # Business info (if valid)
    name = Column(String(255), nullable=True)
    category = Column(String(100), nullable=True)
    address = Column(String(500), nullable=True)

    # Metadata
    searched_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_naver_tennis", "is_tennis", "is_valid"),
    )


class NaverTimeSlot(Base):
    """Time slot availability for a Naver tennis court."""

    __tablename__ = "naver_time_slots"

    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, nullable=False, index=True)

    # Date and time
    slot_date = Column(DateTime, nullable=False)
    slot_hour = Column(Integer, nullable=False)

    # Availability
    is_available = Column(Boolean, default=False)

    # Metadata
    last_checked = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)
    notified_at = Column(DateTime, nullable=True)

    __table_args__ = (
        Index("ix_naver_slot_business_date", "business_id", "slot_date"),
        Index("ix_naver_slot_available", "is_available", "notified_at"),
    )
