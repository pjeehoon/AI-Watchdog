"""Watch target model - what the user wants to monitor."""

from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Boolean, JSON, Enum
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class WatchStatus(enum.Enum):
    """Status of a watch job."""
    ACTIVE = "active"
    PAUSED = "paused"
    TRIGGERED = "triggered"  # Condition was met
    EXPIRED = "expired"  # Past the target date


class DayOfWeek(enum.Enum):
    """Days of the week."""
    MONDAY = 0
    TUESDAY = 1
    WEDNESDAY = 2
    THURSDAY = 3
    FRIDAY = 4
    SATURDAY = 5
    SUNDAY = 6


class Watch(Base):
    """A watch target - monitors a Naver Booking page for availability."""

    __tablename__ = "watches"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    # What to watch
    name = Column(String(200), nullable=False)  # User-friendly name
    booking_url = Column(String(500), nullable=False)  # e.g., booking.naver.com/booking/10/bizes/217811
    business_id = Column(String(50), nullable=False)  # Extracted from URL: 217811

    # When to watch for (target booking criteria)
    # Option 1: Specific date
    target_date = Column(DateTime, nullable=True)  # e.g., 2025-12-14

    # Option 2: Day of week (recurring)
    target_days = Column(JSON, nullable=True)  # e.g., [5, 6] for Sat, Sun

    # Time preferences
    target_time_start = Column(Integer, nullable=True)  # Hour, e.g., 18 for 6PM
    target_time_end = Column(Integer, nullable=True)  # Hour, e.g., 21 for 9PM

    # Status
    status = Column(Enum(WatchStatus), default=WatchStatus.ACTIVE)
    is_auto_book = Column(Boolean, default=False)  # Auto-book when found (Phase 2)

    # Check settings
    check_interval_minutes = Column(Integer, default=5)
    last_checked_at = Column(DateTime, nullable=True)
    last_result = Column(JSON, nullable=True)  # Store last check result

    # Notification tracking
    notified_at = Column(DateTime, nullable=True)  # When user was last notified
    notification_count = Column(Integer, default=0)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="watches")

    def get_target_hours(self) -> list[int]:
        """Get list of target hours to check."""
        if self.target_time_start is None or self.target_time_end is None:
            return list(range(6, 23))  # Default: 6AM to 10PM

        return list(range(self.target_time_start, self.target_time_end + 1))

    def should_check_date(self, date: datetime) -> bool:
        """Check if this date matches watch criteria."""
        # Specific date
        if self.target_date:
            return date.date() == self.target_date.date()

        # Day of week
        if self.target_days:
            return date.weekday() in self.target_days

        return True  # No criteria = check all dates
