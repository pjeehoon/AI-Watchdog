"""Test script for Seoul facility sync."""

import asyncio
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import select, func
from app.database import AsyncSessionLocal, engine, Base
from app.models.seoul_facility import SeoulFacility
from app.services.seoul_sync import SeoulSyncService


async def test_sync():
    """Test syncing facilities from Seoul Open API."""

    print("=" * 60)
    print("Seoul Facility Sync Test")
    print("=" * 60)

    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        print("Database tables created")

    # Run sync
    async with AsyncSessionLocal() as db:
        service = SeoulSyncService(db)

        print("\n--- Syncing tennis courts ---")
        stats = await service.sync_all_facilities("테니스장")
        print(f"Sync stats: {stats}")

        # Query results
        result = await db.execute(select(func.count(SeoulFacility.id)))
        total = result.scalar()
        print(f"\nTotal facilities in DB: {total}")

        # Get by status
        result = await db.execute(
            select(SeoulFacility.status, func.count(SeoulFacility.id))
            .group_by(SeoulFacility.status)
        )
        print("\nBy status:")
        for status, count in result.all():
            print(f"  {status}: {count}")

        # Get by district
        result = await db.execute(
            select(SeoulFacility.district, func.count(SeoulFacility.id))
            .group_by(SeoulFacility.district)
            .order_by(func.count(SeoulFacility.id).desc())
            .limit(10)
        )
        print("\nTop 10 districts:")
        for district, count in result.all():
            print(f"  {district}: {count}")

        # Get available facilities
        print("\n--- Available facilities (접수중) ---")
        available = await service.get_available_facilities()
        print(f"Total available: {len(available)}")

        # Show first 5
        for f in available[:5]:
            print(f"\n  {f.svc_name}")
            print(f"    District: {f.district} | Place: {f.place_name}")
            print(f"    Hours: {f.open_time} - {f.close_time}")
            print(f"    URL: {f.service_url}")


async def test_filter_by_district():
    """Test filtering by district."""

    print("\n" + "=" * 60)
    print("Filter by District Test")
    print("=" * 60)

    async with AsyncSessionLocal() as db:
        service = SeoulSyncService(db)

        # Filter by specific districts
        districts = ["성동구", "마포구"]
        available = await service.get_available_facilities(districts=districts)

        print(f"\nAvailable in {districts}: {len(available)}")
        for f in available[:10]:
            print(f"  {f.district} | {f.place_name} | {f.svc_name}")


if __name__ == "__main__":
    asyncio.run(test_sync())
    asyncio.run(test_filter_by_district())
