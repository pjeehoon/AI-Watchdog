"""Test scraping multiple tennis facilities."""

import sys
import logging
import requests
from datetime import datetime

# Add parent to path for imports
sys.path.insert(0, 'D:\\Git\\Personal\\AI-Watchdog')

from app.services.seoul_scraper import SeoulScraperService

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)


def get_tennis_courts_from_api(limit: int = 10) -> list[dict]:
    """Fetch tennis courts from Seoul Open API."""
    API_KEY = "5055477955706a65383548537a774f"
    url = f"http://openAPI.seoul.go.kr:8088/{API_KEY}/json/ListPublicReservationSport/1/1000/"

    logger.info("Fetching tennis courts from Seoul API...")
    response = requests.get(url, timeout=30)
    data = response.json()

    items = data.get("ListPublicReservationSport", {}).get("row", [])

    # Filter for tennis courts that are accepting reservations
    tennis_courts = [
        item for item in items
        if item.get("MINCLASSNM") == "테니스장" and item.get("SVCSTATNM") == "접수중"
    ]

    logger.info(f"Found {len(tennis_courts)} active tennis courts")
    return tennis_courts[:limit]


def test_multi_facility(num_facilities: int = 5):
    """Test scraping multiple facilities."""

    # Get active tennis courts from API
    tennis_courts = get_tennis_courts_from_api(limit=num_facilities)

    if not tennis_courts:
        logger.error("No active tennis courts found!")
        return

    svc_ids = [court["SVCID"] for court in tennis_courts]

    # Print facility info
    print("\nFacilities to scrape:")
    for court in tennis_courts:
        print(f"  {court['SVCID']}: {court['SVCNM']} ({court.get('AREANM', 'N/A')})")
    print()

    start_time = datetime.now()
    logger.info(f"Starting multi-facility scrape test with {len(svc_ids)} facilities")

    with SeoulScraperService() as scraper:
        results = scraper.get_multiple_facilities(
            svc_ids,
            delay_between=0.5,  # Short delay between facilities
        )

    end_time = datetime.now()
    elapsed = (end_time - start_time).total_seconds()

    # Summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)

    total_available_slots = 0
    facilities_with_slots = 0
    errors = 0

    for svc_id, avail in results.items():
        available = [s for s in avail.time_slots if s.is_available]
        total_available_slots += len(available)

        if available:
            facilities_with_slots += 1

        if avail.error:
            errors += 1
            print(f"\n{svc_id}: ERROR - {avail.error}")
        else:
            print(f"\n{svc_id}:")
            print(f"  Available dates: {len(avail.available_dates)}")
            print(f"  Available slots: {len(available)}")
            for slot in available:
                print(f"    {slot.date} {slot.start_time}~{slot.end_time}")

    print("\n" + "="*60)
    print(f"Total facilities: {len(svc_ids)}")
    print(f"Facilities with availability: {facilities_with_slots}")
    print(f"Total available slots: {total_available_slots}")
    print(f"Errors: {errors}")
    print(f"Time elapsed: {elapsed:.1f} seconds")
    print(f"Average per facility: {elapsed/len(svc_ids):.1f} seconds")
    print("="*60)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('-n', '--num', type=int, default=5, help='Number of facilities to scrape')
    args = parser.parse_args()

    test_multi_facility(num_facilities=args.num)
