"""Test the refactored Seoul scraper with DrissionPage."""

import sys
import logging
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.services.seoul_scraper import SeoulScraperService

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def test_single_facility():
    """Test scraping a single facility."""

    # Sample facility SVC_ID from database (status=접수중)
    # S251106141716382049 = 12월 강남테니스코트
    test_svc_id = "S251106141716382049"

    print(f"\n{'='*60}")
    print(f"Testing Seoul Scraper with DrissionPage")
    print(f"{'='*60}")
    print(f"Facility SVC_ID: {test_svc_id}\n")

    with SeoulScraperService(headless=False) as scraper:
        print("Browser started, fetching calendar data...")

        calendar, day_slots = scraper.get_calendar_and_slots(test_svc_id)

        print(f"\n--- Results ---")
        print(f"Calendar days found: {len(calendar.days)}")

        # Show first 10 days
        for i, (ymd, info) in enumerate(sorted(calendar.days.items())):
            if i >= 10:
                print("  ...")
                break
            reservable = info.get('can_reserve', info.get('reservable', False))
            available = info.get('available_count', 0)
            print(f"  {ymd}: reservable={reservable}, available={available}")

        print(f"\nDays with slot details: {len(day_slots)}")
        for day in day_slots:
            available_slots = [s for s in day.slots if s.is_available]
            print(f"  {day.date}: {len(day.slots)} slots ({len(available_slots)} available)")
            for slot in day.slots[:5]:  # Show first 5
                status = "AVAILABLE" if slot.is_available else "full"
                print(f"    {slot.hour:02d}:{slot.minute:02d} - {status} ({slot.remaining_capacity}/{slot.total_capacity})")
            if len(day.slots) > 5:
                print(f"    ... and {len(day.slots) - 5} more slots")

    print(f"\n{'='*60}")
    print("Test completed!")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    test_single_facility()
