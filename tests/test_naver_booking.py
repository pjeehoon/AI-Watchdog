"""Test script for Naver Booking automation."""

import asyncio
from datetime import date, timedelta

# Add parent directory to path
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.services.naver_booking import NaverBookingService, check_naver_booking


async def test_check_availability():
    """Test checking availability for 내곡 테니스장."""

    # Business IDs from your examples
    business_ids = [
        "217811",  # 내곡 테니스장
        "210031",  # Second test location
    ]

    # Check for next Saturday
    today = date.today()
    days_until_saturday = (5 - today.weekday()) % 7
    if days_until_saturday == 0:
        days_until_saturday = 7  # Next Saturday if today is Saturday
    next_saturday = today + timedelta(days=days_until_saturday)

    print(f"\n{'='*60}")
    print(f"Testing Naver Booking Availability Check")
    print(f"Target date: {next_saturday} (Saturday)")
    print(f"Target hours: 06:00 - 22:00 (all day)")
    print(f"{'='*60}\n")

    for business_id in business_ids:
        print(f"\n--- Checking business ID: {business_id} ---")

        result = await check_naver_booking(
            business_id=business_id,
            target_date=next_saturday,
            target_hours=list(range(6, 22)),  # 6AM to 9PM
            headless=False,  # Set to True for production, False to see browser
        )

        print(f"Success: {result.success}")
        print(f"Date: {result.date}")
        print(f"Checked at: {result.checked_at}")

        if result.error:
            print(f"Error: {result.error}")

        if result.slots:
            print(f"\nFound {len(result.slots)} slots:")
            for slot in result.slots:
                status = "✅ Available" if slot.available else "❌ Closed"
                print(f"  {slot.label}: {status}")

            if result.has_availability:
                print(f"\n🎉 AVAILABLE SLOTS FOUND!")
                for slot in result.available_slots:
                    print(f"  → {slot.label}")
        else:
            print("No slots found (selector may need adjustment)")


async def test_with_login():
    """Test with Naver login (for logged-in only features)."""

    print("\n--- Testing with Login ---")
    print("Note: Naver has strong bot detection. This may fail.")

    async with NaverBookingService(headless=False) as service:
        # You would need to provide actual credentials
        # success = await service.login("your_username", "your_password")
        # print(f"Login: {'Success' if success else 'Failed'}")

        # Then check availability
        result = await service.check_availability(
            business_id="217811",
            target_date=date.today() + timedelta(days=1),
            target_hours=[18, 19, 20],
        )
        print(f"Check result: {result.success}")


if __name__ == "__main__":
    # Run the test
    asyncio.run(test_check_availability())
