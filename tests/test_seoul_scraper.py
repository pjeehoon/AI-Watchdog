"""Test script for Seoul reservation site scraper."""

import asyncio
import sys
import logging
from datetime import date, timedelta
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.services.seoul_scraper import SeoulScraperService

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')


async def test_calendar_scraper():
    """Test the calendar and time slot scraper."""

    # Test with facilities that are accepting reservations
    test_services = [
        "S241119091923635348",  # 테니스장1(평일)-응봉공원
    ]

    print(f"\n{'='*60}")
    print("Seoul Reservation Site - Calendar & Slot Scraper Test")
    print(f"{'='*60}\n")

    async with SeoulScraperService(headless=True) as scraper:
        for svc_id in test_services:
            print(f"\n--- Testing: {svc_id} ---")

            calendar, day_slots = await scraper.get_calendar_and_slots(svc_id)

            print(f"\nCalendar data:")
            print(f"  Total days in calendar: {len(calendar.days)}")

            # Show days with availability
            reservable_days = [
                (ymd, info) for ymd, info in calendar.days.items()
                if info.get("can_reserve")
            ]
            print(f"  Days with can_reserve=True: {len(reservable_days)}")

            for ymd, info in list(reservable_days)[:5]:
                avail = info.get("available_count", 0)
                total = info.get("total_count", 0)
                print(f"    {ymd}: {avail}/{total} available")

            print(f"\nDetailed time slots for {len(day_slots)} days:")
            for day_avail in day_slots:
                print(f"\n  {day_avail.date} ({day_avail.date.strftime('%A')}):")
                available_count = sum(1 for s in day_avail.slots if s.is_available)
                print(f"    Total slots: {len(day_avail.slots)}, Available: {available_count}")

                for slot in day_avail.slots[:10]:
                    status = "✅" if slot.is_available else "❌"
                    time_str = f"{slot.hour:02d}:{slot.minute:02d}"
                    capacity = f"({slot.remaining_capacity}/{slot.total_capacity})"
                    print(f"      {status} {time_str} {capacity}")

                if len(day_avail.slots) > 10:
                    print(f"      ... and {len(day_avail.slots) - 10} more")


async def test_single_facility_debug():
    """Test with visible browser for debugging."""

    svc_id = "S241119091923635348"  # 응봉공원 테니스장1

    print(f"\n{'='*60}")
    print(f"Debug Test (visible browser)")
    print(f"SVC ID: {svc_id}")
    print(f"{'='*60}\n")

    async with SeoulScraperService(headless=False) as scraper:
        calendar, day_slots = await scraper.get_calendar_and_slots(svc_id)

        print(f"Calendar days: {len(calendar.days)}")
        print(f"Days with slots: {len(day_slots)}")

        for day in day_slots:
            print(f"\n{day.date}:")
            for slot in day.slots:
                status = "Available" if slot.is_available else "Full"
                print(f"  {slot.hour:02d}:{slot.minute:02d} - {status}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--debug", action="store_true", help="Run with visible browser")
    args = parser.parse_args()

    if args.debug:
        asyncio.run(test_single_facility_debug())
    else:
        asyncio.run(test_calendar_scraper())
