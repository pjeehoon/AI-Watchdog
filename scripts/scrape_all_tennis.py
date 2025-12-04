"""Continuously scrape all tennis courts and notify users."""

import asyncio
import sys
import logging
from datetime import datetime
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import select, update
from app.database import engine, AsyncSessionLocal, Base
from app.models.seoul_facility import SeoulFacility, SeoulTimeSlot, UserPreference
from app.models.user import User
from app.services.seoul_sync import SeoulSyncService
from app.services.seoul_scraper import SeoulScraperService
from app.services.notifier import NotificationService

logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)
logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)

# Config
DELAY_BETWEEN_CYCLES = 60  # 1 minute


async def init_database():
    """Initialize database tables."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def sync_facilities():
    """Sync tennis court facilities from Seoul API."""
    async with AsyncSessionLocal() as db:
        service = SeoulSyncService(db)
        stats = await service.sync_all_facilities(facility_type="테니스장")
        logger.info(f"Sync: {stats['created']} new, {stats['updated']} updated")


async def get_active_tennis_courts() -> list[str]:
    """Get service IDs of active tennis courts."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(SeoulFacility.svc_id)
            .where(SeoulFacility.subcategory == "테니스장")
            .where(SeoulFacility.status == "접수중")
        )
        return [row[0] for row in result.fetchall()]


async def scrape_and_save(scraper: SeoulScraperService, svc_id: str) -> dict:
    """Scrape one facility and save to database (upsert logic)."""
    availability = scraper.get_facility_availability(svc_id)

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(SeoulFacility).where(SeoulFacility.svc_id == svc_id)
        )
        facility = result.scalar_one_or_none()
        if not facility:
            return {"error": "not found"}

        slots_updated = 0
        slots_created = 0
        available_count = 0

        for slot in availability.time_slots:
            try:
                hour, minute = map(int, slot.start_time.split(':'))
                slot_date = datetime.strptime(slot.date, "%Y%m%d").date()
            except:
                continue

            # Check if slot exists
            existing = await db.execute(
                select(SeoulTimeSlot).where(
                    SeoulTimeSlot.facility_id == facility.id,
                    SeoulTimeSlot.slot_date == slot_date,
                    SeoulTimeSlot.slot_hour == hour,
                    SeoulTimeSlot.slot_minute == minute,
                )
            )
            existing_slot = existing.scalar_one_or_none()

            if existing_slot:
                # Update existing slot
                was_available = existing_slot.is_available
                existing_slot.is_available = slot.is_available
                existing_slot.total_capacity = slot.total
                existing_slot.remaining_capacity = slot.total - slot.current
                existing_slot.last_checked = datetime.utcnow()

                # Reset notified_at if slot became available again
                if slot.is_available and not was_available:
                    existing_slot.notified_at = None

                slots_updated += 1
            else:
                # Create new slot
                time_slot = SeoulTimeSlot(
                    facility_id=facility.id,
                    slot_date=slot_date,
                    slot_hour=hour,
                    slot_minute=minute,
                    is_available=slot.is_available,
                    total_capacity=slot.total,
                    remaining_capacity=slot.total - slot.current,
                    last_checked=datetime.utcnow(),
                    notified_at=None,
                )
                db.add(time_slot)
                slots_created += 1

            if slot.is_available:
                available_count += 1

        await db.commit()

    return {
        "created": slots_created,
        "updated": slots_updated,
        "available": available_count,
        "error": availability.error,
        "facility_id": facility.id,
        "district": facility.district,
    }


async def match_and_notify():
    """Match available slots against user preferences and send notifications."""
    notifier = NotificationService()

    async with AsyncSessionLocal() as db:
        # Get all active preferences
        prefs_result = await db.execute(
            select(UserPreference, User)
            .join(User, UserPreference.user_id == User.id)
            .where(UserPreference.is_active == True)
        )

        for pref, user in prefs_result.fetchall():
            if not user.push_token:
                continue

            # Parse preference criteria
            districts = [d.strip() for d in (pref.districts or "").split(",") if d.strip()]
            hours = [int(h) for h in (pref.preferred_hours or "").split(",") if h.strip()]
            days = [int(d) for d in (pref.preferred_days or "").split(",") if d.strip()]

            # Build query for matching slots (only not-yet-notified)
            query = (
                select(SeoulTimeSlot, SeoulFacility)
                .join(SeoulFacility, SeoulTimeSlot.facility_id == SeoulFacility.id)
                .where(SeoulTimeSlot.is_available == True)
                .where(SeoulTimeSlot.notified_at == None)
            )

            if districts:
                query = query.where(SeoulFacility.district.in_(districts))
            if hours:
                query = query.where(SeoulTimeSlot.slot_hour.in_(hours))

            result = await db.execute(query)
            matches = result.fetchall()

            # Filter by day of week
            if days:
                matches = [(slot, fac) for slot, fac in matches
                          if slot.slot_date.weekday() in days]

            if matches:
                # Group by facility for cleaner notification
                by_facility = {}
                slot_ids = []
                for slot, facility in matches:
                    slot_ids.append(slot.id)
                    if facility.svc_name not in by_facility:
                        by_facility[facility.svc_name] = []
                    by_facility[facility.svc_name].append(
                        f"{slot.slot_date} {slot.slot_hour}:00"
                    )

                # Build notification message
                lines = []
                for name, times in list(by_facility.items())[:3]:
                    lines.append(f"• {name}: {', '.join(times[:3])}")

                message = "\n".join(lines)
                if len(by_facility) > 3:
                    message += f"\n... and {len(by_facility) - 3} more"

                await notifier.notify_user(
                    user.id,
                    f"🎾 {len(matches)} slots available!",
                    message
                )
                logger.info(f"Notified user {user.id}: {len(matches)} new matches")

                # Mark slots as notified
                await db.execute(
                    update(SeoulTimeSlot)
                    .where(SeoulTimeSlot.id.in_(slot_ids))
                    .values(notified_at=datetime.utcnow())
                )
                await db.commit()


async def run_cycle(scraper: SeoulScraperService) -> dict:
    """Run one scrape cycle."""
    svc_ids = await get_active_tennis_courts()
    logger.info(f"Scraping {len(svc_ids)} courts...")

    stats = {"total": len(svc_ids), "available": 0, "errors": 0}

    for i, svc_id in enumerate(svc_ids):
        try:
            result = await scrape_and_save(scraper, svc_id)
            if result.get("error"):
                stats["errors"] += 1
            if result.get("available", 0) > 0:
                stats["available"] += 1
                logger.info(f"  [{i+1}/{len(svc_ids)}] {result['district']}: {result['available']} available")
        except Exception as e:
            stats["errors"] += 1
            logger.error(f"  [{i+1}/{len(svc_ids)}] Error: {e}")

        await asyncio.sleep(0.3)  # Small delay between facilities

    return stats


async def main():
    """Main continuous loop."""
    logger.info("Starting continuous tennis court scraper...")

    await init_database()
    await sync_facilities()

    # Start browser once, never close
    scraper = SeoulScraperService()
    scraper.start()
    logger.info("Browser started - will keep running forever")

    cycle = 0
    while True:
        cycle += 1
        start = datetime.now()
        logger.info(f"\n{'='*50}")
        logger.info(f"CYCLE {cycle} - {start.strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info(f"{'='*50}")

        try:
            stats = await run_cycle(scraper)
            elapsed = (datetime.now() - start).total_seconds()

            logger.info(f"Cycle {cycle} complete: {stats['available']} with availability, "
                       f"{stats['errors']} errors, {elapsed:.0f}s")

            # Match preferences and notify in background (don't wait)
            asyncio.create_task(match_and_notify())

        except Exception as e:
            logger.error(f"Cycle {cycle} failed: {e}")

        logger.info(f"Waiting {DELAY_BETWEEN_CYCLES}s until next cycle...")
        await asyncio.sleep(DELAY_BETWEEN_CYCLES)


if __name__ == "__main__":
    asyncio.run(main())
