"""Watch management API endpoints."""

import re
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Watch, WatchStatus, User
from app.api.auth import get_current_user

router = APIRouter()


# Pydantic models
class WatchCreate(BaseModel):
    name: str
    booking_url: str
    target_date: datetime | None = None
    target_days: list[int] | None = None  # 0=Mon, 6=Sun
    target_time_start: int | None = None  # Hour 0-23
    target_time_end: int | None = None
    check_interval_minutes: int = 5

    @field_validator("booking_url")
    @classmethod
    def validate_booking_url(cls, v: str) -> str:
        if "booking.naver.com" not in v:
            raise ValueError("URL must be from booking.naver.com")
        return v

    @field_validator("target_days")
    @classmethod
    def validate_target_days(cls, v: list[int] | None) -> list[int] | None:
        if v:
            for day in v:
                if not 0 <= day <= 6:
                    raise ValueError("Days must be 0-6 (Mon-Sun)")
        return v

    @field_validator("target_time_start", "target_time_end")
    @classmethod
    def validate_hours(cls, v: int | None) -> int | None:
        if v is not None and not 0 <= v <= 23:
            raise ValueError("Hours must be 0-23")
        return v


class WatchUpdate(BaseModel):
    name: str | None = None
    target_date: datetime | None = None
    target_days: list[int] | None = None
    target_time_start: int | None = None
    target_time_end: int | None = None
    check_interval_minutes: int | None = None
    status: WatchStatus | None = None


class WatchResponse(BaseModel):
    id: int
    name: str
    booking_url: str
    business_id: str
    target_date: datetime | None
    target_days: list[int] | None
    target_time_start: int | None
    target_time_end: int | None
    status: WatchStatus
    check_interval_minutes: int
    last_checked_at: datetime | None
    last_result: dict | None
    notified_at: datetime | None
    notification_count: int
    created_at: datetime

    class Config:
        from_attributes = True


def extract_business_id(url: str) -> str:
    """Extract business ID from Naver Booking URL."""
    # Pattern: booking.naver.com/booking/10/bizes/217811
    match = re.search(r'/bizes/(\d+)', url)
    if match:
        return match.group(1)
    raise ValueError(f"Could not extract business ID from URL: {url}")


# Endpoints
@router.post("/", response_model=WatchResponse)
async def create_watch(
    data: WatchCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new watch."""
    try:
        business_id = extract_business_id(data.booking_url)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    watch = Watch(
        user_id=user.id,
        name=data.name,
        booking_url=data.booking_url,
        business_id=business_id,
        target_date=data.target_date,
        target_days=data.target_days,
        target_time_start=data.target_time_start,
        target_time_end=data.target_time_end,
        check_interval_minutes=data.check_interval_minutes,
    )
    db.add(watch)
    await db.commit()
    await db.refresh(watch)

    return watch


@router.get("/", response_model=list[WatchResponse])
async def list_watches(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all watches for current user."""
    result = await db.execute(
        select(Watch)
        .where(Watch.user_id == user.id)
        .order_by(Watch.created_at.desc())
    )
    return result.scalars().all()


@router.get("/{watch_id}", response_model=WatchResponse)
async def get_watch(
    watch_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a specific watch."""
    result = await db.execute(
        select(Watch).where(Watch.id == watch_id, Watch.user_id == user.id)
    )
    watch = result.scalar_one_or_none()

    if not watch:
        raise HTTPException(status_code=404, detail="Watch not found")

    return watch


@router.patch("/{watch_id}", response_model=WatchResponse)
async def update_watch(
    watch_id: int,
    data: WatchUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update a watch."""
    result = await db.execute(
        select(Watch).where(Watch.id == watch_id, Watch.user_id == user.id)
    )
    watch = result.scalar_one_or_none()

    if not watch:
        raise HTTPException(status_code=404, detail="Watch not found")

    # Update fields
    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(watch, field, value)

    await db.commit()
    await db.refresh(watch)

    return watch


@router.delete("/{watch_id}")
async def delete_watch(
    watch_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a watch."""
    result = await db.execute(
        select(Watch).where(Watch.id == watch_id, Watch.user_id == user.id)
    )
    watch = result.scalar_one_or_none()

    if not watch:
        raise HTTPException(status_code=404, detail="Watch not found")

    await db.delete(watch)
    await db.commit()

    return {"message": "Watch deleted"}


@router.post("/{watch_id}/check")
async def trigger_check(
    watch_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Manually trigger a check for a watch."""
    from app.services.naver_booking import check_naver_booking
    from datetime import date, timedelta

    result = await db.execute(
        select(Watch).where(Watch.id == watch_id, Watch.user_id == user.id)
    )
    watch = result.scalar_one_or_none()

    if not watch:
        raise HTTPException(status_code=404, detail="Watch not found")

    # Determine date to check
    if watch.target_date:
        check_date = watch.target_date.date()
    elif watch.target_days:
        # Find next matching day
        today = date.today()
        for i in range(7):
            check_day = today + timedelta(days=i)
            if check_day.weekday() in watch.target_days:
                check_date = check_day
                break
        else:
            check_date = today
    else:
        check_date = date.today()

    # Run check
    availability = await check_naver_booking(
        business_id=watch.business_id,
        target_date=check_date,
        target_hours=watch.get_target_hours(),
        headless=True,
    )

    # Update watch
    watch.last_checked_at = datetime.utcnow()
    watch.last_result = {
        "date": str(check_date),
        "success": availability.success,
        "available_count": len(availability.available_slots),
        "slots": [{"hour": s.hour, "available": s.available, "label": s.label} for s in availability.slots],
        "error": availability.error,
    }
    await db.commit()

    return {
        "success": availability.success,
        "date": str(check_date),
        "available": availability.has_availability,
        "available_slots": [
            {"hour": s.hour, "label": s.label}
            for s in availability.available_slots
        ],
        "error": availability.error,
    }
