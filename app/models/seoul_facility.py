"""Seoul public reservation facility models."""

from datetime import datetime, date
from sqlalchemy import Column, Integer, String, DateTime, Float, Boolean, Date, ForeignKey, Index
from sqlalchemy.orm import relationship
from app.database import Base


class SeoulFacility(Base):
    """Seoul public reservation facility (from Open API)."""

    __tablename__ = "seoul_facilities"

    id = Column(Integer, primary_key=True, index=True)

    # From Open API
    svc_id = Column(String(50), unique=True, nullable=False, index=True)  # SVCID
    svc_name = Column(String(255), nullable=False)  # SVCNM
    category = Column(String(50))  # MAXCLASSNM (체육시설)
    subcategory = Column(String(50))  # MINCLASSNM (테니스장)
    status = Column(String(50))  # SVCSTATNM (접수중, 예약마감, etc.)
    payment_type = Column(String(20))  # PAYATNM (유료, 무료)

    # Location
    place_name = Column(String(100))  # PLACENM
    district = Column(String(50), index=True)  # AREANM
    latitude = Column(Float)  # Y
    longitude = Column(Float)  # X

    # Operating info
    open_time = Column(String(10))  # V_MIN (07:00)
    close_time = Column(String(10))  # V_MAX (19:00)
    service_url = Column(String(500))  # SVCURL
    image_url = Column(String(500))  # IMGURL
    phone = Column(String(50))  # TELNO

    # Service period
    service_start = Column(DateTime)  # SVCOPNBGNDT
    service_end = Column(DateTime)  # SVCOPNENDDT
    receipt_start = Column(DateTime)  # RCPTBGNDT
    receipt_end = Column(DateTime)  # RCPTENDDT

    # Reservation rules
    rev_std_day = Column(Integer)  # REVSTDDAY (how many days before)
    rev_std_day_name = Column(String(20))  # REVSTDDAYNM (이용일, 접수일)

    # Metadata
    detail_content = Column(String(5000))  # DTLCONT (description)
    last_synced = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    time_slots = relationship("SeoulTimeSlot", back_populates="facility", cascade="all, delete-orphan")


class SeoulTimeSlot(Base):
    """Time slot availability for a facility on a specific date."""

    __tablename__ = "seoul_time_slots"

    id = Column(Integer, primary_key=True, index=True)
    facility_id = Column(Integer, ForeignKey("seoul_facilities.id", ondelete="CASCADE"), nullable=False)

    # Date and time
    slot_date = Column(Date, nullable=False, index=True)
    slot_hour = Column(Integer, nullable=False)  # 0-23
    slot_minute = Column(Integer, default=0)  # 0, 30 for half-hour slots

    # Availability
    is_available = Column(Boolean, default=False)
    total_capacity = Column(Integer, default=1)  # Some facilities have multiple courts
    remaining_capacity = Column(Integer, default=0)

    # Metadata
    last_checked = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)
    notified_at = Column(DateTime, nullable=True)  # When user was notified about this slot

    # Relationships
    facility = relationship("SeoulFacility", back_populates="time_slots")

    __table_args__ = (
        Index("ix_slot_facility_date", "facility_id", "slot_date"),
        Index("ix_slot_available", "is_available", "slot_date"),
    )


class UserPreference(Base):
    """User preferences for finding available slots."""

    __tablename__ = "user_preferences"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    # Filter criteria
    facility_type = Column(String(50), default="테니스장")  # subcategory filter
    districts = Column(String(500))  # Comma-separated list of districts
    preferred_hours = Column(String(100))  # Comma-separated hours (e.g., "18,19,20")
    preferred_days = Column(String(50))  # Comma-separated days (0=Mon, 6=Sun)

    # Notification settings
    notify_on_available = Column(Boolean, default=True)
    notify_on_cancellation = Column(Boolean, default=True)  # When someone cancels

    # Metadata
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
