"""Tennis court availability API endpoints."""

from datetime import date, datetime
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.seoul_facility import SeoulFacility, SeoulTimeSlot

router = APIRouter(prefix="/api/tennis", tags=["tennis"])


@router.get("/districts")
async def get_districts(db: AsyncSession = Depends(get_db)):
    """Get all districts with active tennis courts."""
    result = await db.execute(
        select(
            SeoulFacility.district,
            func.count(func.distinct(SeoulFacility.place_name)).label("place_count")
        )
        .where(SeoulFacility.subcategory == "테니스장")
        .where(SeoulFacility.status == "접수중")
        .group_by(SeoulFacility.district)
        .order_by(SeoulFacility.district)
    )

    districts = []
    for row in result.fetchall():
        districts.append({
            "name": row[0],
            "place_count": row[1]
        })

    return {"districts": districts}


@router.get("/facilities")
async def get_facilities(
    district: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """Get tennis court facilities, optionally filtered by district."""
    query = select(SeoulFacility).where(
        SeoulFacility.subcategory == "테니스장",
        SeoulFacility.status == "접수중"
    )

    if district:
        query = query.where(SeoulFacility.district == district)

    query = query.order_by(SeoulFacility.district, SeoulFacility.svc_name)
    result = await db.execute(query)

    facilities = []
    for facility in result.scalars().all():
        facilities.append({
            "id": facility.id,
            "svc_id": facility.svc_id,
            "name": facility.svc_name,
            "district": facility.district,
            "place_name": facility.place_name,
            "open_time": facility.open_time,
            "close_time": facility.close_time,
        })

    return {"facilities": facilities}


@router.get("/slots")
async def get_available_slots(
    district: Optional[str] = None,
    facility_id: Optional[int] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    hour_from: Optional[int] = Query(None, ge=0, le=23),
    hour_to: Optional[int] = Query(None, ge=0, le=23),
    weekdays_only: bool = False,
    weekends_only: bool = False,
    db: AsyncSession = Depends(get_db)
):
    """Get available time slots with filters."""

    # Default date_from to today if not specified
    if not date_from:
        date_from = date.today().isoformat()

    # Get current datetime for filtering past slots
    now = datetime.now()
    today = now.date()
    current_hour = now.hour

    # Base query
    query = select(
        SeoulTimeSlot,
        SeoulFacility.svc_id,
        SeoulFacility.svc_name,
        SeoulFacility.district,
        SeoulFacility.place_name
    ).join(
        SeoulFacility, SeoulTimeSlot.facility_id == SeoulFacility.id
    ).where(
        SeoulTimeSlot.is_available == True
    )

    # Filter by district
    if district:
        query = query.where(SeoulFacility.district == district)

    # Filter by facility
    if facility_id:
        query = query.where(SeoulTimeSlot.facility_id == facility_id)

    # Filter by date range
    if date_from:
        query = query.where(SeoulTimeSlot.slot_date >= date_from)
    if date_to:
        query = query.where(SeoulTimeSlot.slot_date <= date_to)

    # Filter by hour range
    if hour_from is not None:
        query = query.where(SeoulTimeSlot.slot_hour >= hour_from)
    if hour_to is not None:
        query = query.where(SeoulTimeSlot.slot_hour <= hour_to)

    # Order by date and time
    query = query.order_by(SeoulTimeSlot.slot_date, SeoulTimeSlot.slot_hour)

    result = await db.execute(query)

    slots = []
    for row in result.fetchall():
        slot = row[0]
        svc_id = row[1]
        slot_date = slot.slot_date

        # Skip past time slots for today
        if slot_date == today and slot.slot_hour <= current_hour:
            continue

        # Filter weekdays/weekends in Python (SQLite doesn't have good date functions)
        day_of_week = slot_date.weekday()  # 0=Monday, 6=Sunday
        is_weekend = day_of_week >= 5

        if weekdays_only and is_weekend:
            continue
        if weekends_only and not is_weekend:
            continue

        # Generate reservation URL
        reservation_url = f"https://yeyak.seoul.go.kr/web/reservation/selectReservView.do?rsv_svc_id={svc_id}"

        slots.append({
            "id": slot.id,
            "facility_id": slot.facility_id,
            "svc_id": svc_id,
            "facility_name": row[2],
            "district": row[3],
            "place_name": row[4],
            "date": slot_date.isoformat(),
            "day_of_week": ["월", "화", "수", "목", "금", "토", "일"][day_of_week],
            "hour": slot.slot_hour,
            "time": f"{slot.slot_hour:02d}:00",
            "is_weekend": is_weekend,
            "reservation_url": reservation_url,
        })

    return {
        "count": len(slots),
        "slots": slots
    }


@router.get("/places")
async def get_places(
    district: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """Get places (grouped tennis court locations) with their courts."""

    query = select(
        SeoulFacility.place_name,
        SeoulFacility.district,
        func.count(SeoulFacility.id).label("court_count"),
        func.group_concat(SeoulFacility.id).label("facility_ids"),
        func.group_concat(SeoulFacility.svc_name, '|||').label("court_names"),
    ).where(
        SeoulFacility.subcategory == "테니스장",
        SeoulFacility.status == "접수중"
    ).group_by(
        SeoulFacility.district,
        SeoulFacility.place_name
    ).order_by(
        SeoulFacility.district,
        SeoulFacility.place_name
    )

    if district:
        query = query.where(SeoulFacility.district == district)

    result = await db.execute(query)

    places = []
    for row in result.fetchall():
        facility_ids = [int(x) for x in row[3].split(',')] if row[3] else []
        court_names = row[4].split('|||') if row[4] else []

        courts = []
        for i, fid in enumerate(facility_ids):
            courts.append({
                "id": fid,
                "name": court_names[i] if i < len(court_names) else f"Court {i+1}"
            })

        places.append({
            "place_name": row[0],
            "district": row[1],
            "court_count": row[2],
            "courts": courts,
        })

    return {"places": places}


@router.get("/summary")
async def get_summary(db: AsyncSession = Depends(get_db)):
    """Get summary statistics."""

    # Total facilities
    facility_count = await db.execute(
        select(func.count()).select_from(SeoulFacility)
        .where(SeoulFacility.subcategory == "테니스장")
        .where(SeoulFacility.status == "접수중")
    )

    # Total available slots
    slot_count = await db.execute(
        select(func.count()).select_from(SeoulTimeSlot)
        .where(SeoulTimeSlot.is_available == True)
    )

    # Last updated
    last_check = await db.execute(
        select(func.max(SeoulTimeSlot.last_checked))
    )

    return {
        "total_facilities": facility_count.scalar(),
        "total_available_slots": slot_count.scalar(),
        "last_updated": last_check.scalar(),
    }
