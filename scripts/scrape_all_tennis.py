"""Scrape all tennis courts and store in database."""

import asyncio
import sys
import logging
from datetime import datetime

# Add parent to path
sys.path.insert(0, 'D:\\Git\\Personal\\AI-Watchdog')

from sqlalchemy import select, func, delete
from app.database import engine, AsyncSessionLocal, Base
from app.models.seoul_facility import SeoulFacility, SeoulTimeSlot
from app.services.seoul_sync import SeoulSyncService
from app.services.seoul_scraper import SeoulScraperService, scrape_and_save_availability

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)

# Reduce SQLAlchemy noise
logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)


async def init_database():
    """Initialize database tables."""
    logger.info("Initializing database...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database initialized")


async def sync_facilities():
    """Sync tennis court facilities from Seoul API."""
    logger.info("Syncing facilities from Seoul API...")
    async with AsyncSessionLocal() as db:
        service = SeoulSyncService(db)
        stats = await service.sync_all_facilities(facility_type="테니스장")
        logger.info(f"Sync complete: {stats}")
        return stats


async def get_active_tennis_courts() -> list[str]:
    """Get service IDs of active tennis courts."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(SeoulFacility.svc_id)
            .where(SeoulFacility.subcategory == "테니스장")
            .where(SeoulFacility.status == "접수중")
        )
        svc_ids = [row[0] for row in result.fetchall()]
        logger.info(f"Found {len(svc_ids)} active tennis courts")
        return svc_ids


async def scrape_all_courts(svc_ids: list[str]):
    """Scrape all courts, saving each one immediately."""
    total = len(svc_ids)
    total_slots = 0
    total_errors = 0
    facilities_with_slots = 0

    start_time = datetime.now()

    # Use a single browser session for all facilities
    with SeoulScraperService() as scraper:
        for i, svc_id in enumerate(svc_ids):
            logger.info(f"[{i+1}/{total}] Scraping {svc_id}...")

            try:
                # Scrape this facility
                availability = scraper.get_facility_availability(svc_id)

                # Save immediately to database
                async with AsyncSessionLocal() as db:
                    # Get facility from DB
                    result = await db.execute(
                        select(SeoulFacility).where(SeoulFacility.svc_id == svc_id)
                    )
                    facility = result.scalar_one_or_none()

                    if not facility:
                        logger.warning(f"  Facility not found in DB: {svc_id}")
                        continue

                    # Delete old slots
                    await db.execute(
                        delete(SeoulTimeSlot).where(SeoulTimeSlot.facility_id == facility.id)
                    )

                    # Save new slots
                    slots_saved = 0
                    for slot in availability.time_slots:
                        try:
                            hour, minute = map(int, slot.start_time.split(':'))
                            slot_date = datetime.strptime(slot.date, "%Y%m%d").date()
                        except:
                            continue

                        time_slot = SeoulTimeSlot(
                            facility_id=facility.id,
                            slot_date=slot_date,
                            slot_hour=hour,
                            slot_minute=minute,
                            is_available=slot.is_available,
                            total_capacity=slot.total,
                            remaining_capacity=slot.total - slot.current,
                            last_checked=datetime.utcnow(),
                        )
                        db.add(time_slot)
                        slots_saved += 1

                    await db.commit()

                    available = [s for s in availability.time_slots if s.is_available]
                    total_slots += slots_saved
                    if available:
                        facilities_with_slots += 1

                    if availability.error:
                        total_errors += 1
                        logger.info(f"  ERROR: {availability.error}")
                    else:
                        logger.info(f"  {len(availability.available_dates)} dates, {len(available)} available slots - SAVED")

            except Exception as e:
                logger.error(f"  Exception: {e}")
                total_errors += 1

            # Small delay between facilities
            if i < total - 1:
                await asyncio.sleep(0.5)

    elapsed = (datetime.now() - start_time).total_seconds()

    return {
        "total_facilities": total,
        "total_slots": total_slots,
        "total_errors": total_errors,
        "facilities_with_slots": facilities_with_slots,
        "elapsed_seconds": elapsed,
    }


async def print_summary():
    """Print summary of stored data."""
    async with AsyncSessionLocal() as db:
        # Count facilities
        facility_count = await db.execute(
            select(func.count()).select_from(SeoulFacility)
            .where(SeoulFacility.subcategory == "테니스장")
        )
        total_facilities = facility_count.scalar()

        # Count active facilities
        active_count = await db.execute(
            select(func.count()).select_from(SeoulFacility)
            .where(SeoulFacility.subcategory == "테니스장")
            .where(SeoulFacility.status == "접수중")
        )
        active_facilities = active_count.scalar()

        # Count time slots
        slot_count = await db.execute(
            select(func.count()).select_from(SeoulTimeSlot)
        )
        total_slots = slot_count.scalar()

        # Count available slots
        available_count = await db.execute(
            select(func.count()).select_from(SeoulTimeSlot)
            .where(SeoulTimeSlot.is_available == True)
        )
        available_slots = available_count.scalar()

        # Slots by district
        district_stats = await db.execute(
            select(
                SeoulFacility.district,
                func.count(SeoulTimeSlot.id).label('slot_count')
            )
            .join(SeoulTimeSlot, SeoulFacility.id == SeoulTimeSlot.facility_id)
            .where(SeoulTimeSlot.is_available == True)
            .group_by(SeoulFacility.district)
            .order_by(func.count(SeoulTimeSlot.id).desc())
        )

        print("\n" + "="*60)
        print("DATABASE SUMMARY")
        print("="*60)
        print(f"Total tennis courts: {total_facilities}")
        print(f"Active (접수중): {active_facilities}")
        print(f"Total time slots stored: {total_slots}")
        print(f"Available slots: {available_slots}")
        print("\nAvailable slots by district:")
        for row in district_stats.fetchall():
            print(f"  {row[0]}: {row[1]} slots")
        print("="*60)


async def main():
    """Main function."""
    print("="*60)
    print("SEOUL TENNIS COURT SCRAPER")
    print("="*60)

    # Step 1: Initialize database
    await init_database()

    # Step 2: Sync facilities
    await sync_facilities()

    # Step 3: Get active tennis courts
    svc_ids = await get_active_tennis_courts()

    if not svc_ids:
        logger.error("No active tennis courts found!")
        return

    # Step 4: Scrape all courts
    print(f"\nStarting scrape of {len(svc_ids)} tennis courts...")
    print("Saving each facility immediately to database")
    print("Estimated time: ~20 minutes")
    print("="*60 + "\n")

    stats = await scrape_all_courts(svc_ids)

    print("\n" + "="*60)
    print("SCRAPE COMPLETE")
    print("="*60)
    print(f"Facilities scraped: {stats['total_facilities']}")
    print(f"Facilities with availability: {stats['facilities_with_slots']}")
    print(f"Total slots saved: {stats['total_slots']}")
    print(f"Errors: {stats['total_errors']}")
    print(f"Time elapsed: {stats['elapsed_seconds']:.1f} seconds ({stats['elapsed_seconds']/60:.1f} minutes)")
    print(f"Average per facility: {stats['elapsed_seconds']/stats['total_facilities']:.1f} seconds")

    # Step 5: Print summary
    await print_summary()


if __name__ == "__main__":
    asyncio.run(main())
