"""Discover Naver booking tennis courts by exploring business IDs."""

import asyncio
import argparse
import sys
import logging
from datetime import datetime
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from playwright.async_api import async_playwright
from sqlalchemy import select
from app.database import engine, AsyncSessionLocal, Base
from app.models.naver_business import NaverBusiness

logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)
logging.getLogger('sqlalchemy.engine').setLevel(logging.ERROR)  # Reduce SQL noise

# Known tennis court IDs as starting points
KNOWN_IDS = [210031, 217811]

# Keywords that indicate tennis court
TENNIS_KEYWORDS = ['테니스', 'tennis', 'Tennis', '테니스장']


async def init_database():
    """Initialize database tables."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def is_searched(business_id: int) -> bool:
    """Check if business ID has already been searched."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(NaverBusiness).where(
                NaverBusiness.business_id == business_id,
                NaverBusiness.is_searched == True
            )
        )
        return result.scalar_one_or_none() is not None


async def save_result(business_id: int, is_valid: bool, is_tennis: bool,
                      name: str = None, category: str = None, address: str = None):
    """Save discovery result to database."""
    async with AsyncSessionLocal() as db:
        # Check if exists
        result = await db.execute(
            select(NaverBusiness).where(NaverBusiness.business_id == business_id)
        )
        existing = result.scalar_one_or_none()

        if existing:
            existing.is_searched = True
            existing.is_valid = is_valid
            existing.is_tennis = is_tennis
            existing.name = name
            existing.category = category
            existing.address = address
            existing.searched_at = datetime.utcnow()
        else:
            business = NaverBusiness(
                business_id=business_id,
                is_searched=True,
                is_valid=is_valid,
                is_tennis=is_tennis,
                name=name,
                category=category,
                address=address,
                searched_at=datetime.utcnow(),
            )
            db.add(business)

        await db.commit()


async def check_business(page, business_id: int) -> dict:
    """Check if a business ID is a tennis court."""
    url = f"https://booking.naver.com/booking/10/bizes/{business_id}"

    try:
        response = await page.goto(url, wait_until="domcontentloaded", timeout=10000)

        # Check if page exists (not 404)
        if response.status == 404 or response.status >= 400:
            return {"is_valid": False, "is_tennis": False}

        await page.wait_for_timeout(1500)

        # Get page content
        content = await page.content()

        # Check for error page
        if "페이지를 찾을 수 없습니다" in content or "존재하지 않는" in content:
            return {"is_valid": False, "is_tennis": False}

        # Try to get business name - try multiple selectors
        name = None
        name_selectors = [
            'h2.name', '.biz_name', '.tit_name', '.name_area .name',
            '[class*="name"]', 'h1', 'h2', '.title'
        ]
        for selector in name_selectors:
            try:
                name_el = await page.query_selector(selector)
                if name_el:
                    name = await name_el.text_content()
                    if name and len(name.strip()) > 1:
                        name = name.strip()
                        break
            except:
                pass

        # Try to get category
        category = None
        cat_selectors = ['.category', '.sub_info', '.cate', '[class*="category"]']
        for selector in cat_selectors:
            try:
                cat_el = await page.query_selector(selector)
                if cat_el:
                    category = await cat_el.text_content()
                    if category:
                        category = category.strip()
                        break
            except:
                pass

        # Check if tennis-related (only check name and category, not full page)
        is_tennis = False
        search_text = f"{name or ''} {category or ''}".lower()
        for keyword in TENNIS_KEYWORDS:
            if keyword.lower() in search_text:
                is_tennis = True
                break

        return {
            "is_valid": True,
            "is_tennis": is_tennis,
            "name": name,
            "category": category,
        }

    except Exception as e:
        logger.debug(f"Error checking {business_id}: {e}")
        return {"is_valid": False, "is_tennis": False, "error": str(e)}


async def discover(start_id: int, direction: str, max_count: int = None):
    """
    Discover tennis courts starting from start_id.

    Args:
        start_id: Starting business ID
        direction: 'forward' (+1) or 'backward' (-1)
        max_count: Maximum IDs to check (None = infinite)
    """
    step = 1 if direction == "forward" else -1
    current_id = start_id
    checked = 0
    found_tennis = 0
    found_valid = 0
    consecutive_invalid = 0
    max_consecutive_invalid = 100  # Stop after 100 consecutive invalid IDs

    logger.info(f"Starting discovery from {start_id} going {direction}")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            locale="ko-KR",
        )
        page = await context.new_page()

        try:
            while True:
                # Check if already searched
                if await is_searched(current_id):
                    current_id += step
                    continue  # Silently skip

                # Check business
                result = await check_business(page, current_id)

                # Save result
                await save_result(
                    business_id=current_id,
                    is_valid=result.get("is_valid", False),
                    is_tennis=result.get("is_tennis", False),
                    name=result.get("name"),
                    category=result.get("category"),
                )

                checked += 1

                if result.get("is_valid"):
                    found_valid += 1
                    consecutive_invalid = 0

                    if result.get("is_tennis"):
                        found_tennis += 1
                        logger.info(f"[{current_id}] TENNIS: {result.get('name', 'Unknown')}")
                    else:
                        logger.debug(f"[{current_id}] Valid but not tennis: {result.get('name', 'Unknown')}")
                else:
                    consecutive_invalid += 1
                    logger.debug(f"[{current_id}] Invalid/404")

                # Progress log every 50
                if checked % 50 == 0:
                    logger.info(f"Progress: checked={checked}, valid={found_valid}, tennis={found_tennis}")

                # Stop conditions
                if max_count and checked >= max_count:
                    logger.info(f"Reached max count ({max_count})")
                    break

                if consecutive_invalid >= max_consecutive_invalid:
                    logger.info(f"Stopping: {consecutive_invalid} consecutive invalid IDs")
                    break

                if current_id <= 0 and direction == "backward":
                    logger.info("Reached ID 0, stopping")
                    break

                current_id += step
                await asyncio.sleep(0.5)  # Rate limit

        finally:
            await browser.close()

    logger.info(f"Discovery complete: checked={checked}, valid={found_valid}, tennis={found_tennis}")
    return {"checked": checked, "valid": found_valid, "tennis": found_tennis}


async def print_summary():
    """Print summary of discovered tennis courts."""
    async with AsyncSessionLocal() as db:
        # Count total searched
        result = await db.execute(
            select(NaverBusiness).where(NaverBusiness.is_searched == True)
        )
        all_searched = result.scalars().all()

        if not all_searched:
            print("No businesses searched yet.")
            return

        # Get stats
        business_ids = [b.business_id for b in all_searched]
        tennis_courts = [b for b in all_searched if b.is_tennis]
        valid_count = len([b for b in all_searched if b.is_valid])

        print("\n" + "="*60)
        print("NAVER BOOKING DISCOVERY SUMMARY")
        print("="*60)
        print(f"Total searched: {len(all_searched)}")
        print(f"Valid businesses: {valid_count}")
        print(f"Tennis courts found: {len(tennis_courts)}")
        print(f"\nSearch range: {min(business_ids)} ~ {max(business_ids)}")
        print(f"  (gap: {max(business_ids) - min(business_ids) + 1} IDs)")
        print("\nTennis courts:")
        for court in sorted(tennis_courts, key=lambda x: x.business_id):
            print(f"  [{court.business_id}] {court.name or 'Unknown'}")
        print("="*60)


async def refresh_missing_names():
    """Re-check tennis courts with missing names."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(NaverBusiness).where(
                NaverBusiness.is_tennis == True,
                NaverBusiness.name == None
            )
        )
        missing = result.scalars().all()

        if not missing:
            print("All tennis courts have names.")
            return

        print(f"Found {len(missing)} tennis courts with missing names. Re-checking...")

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                viewport={"width": 1280, "height": 800},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                locale="ko-KR",
            )
            page = await context.new_page()

            for business in missing:
                result = await check_business(page, business.business_id)
                if result.get("name"):
                    business.name = result["name"]
                    business.category = result.get("category")
                    print(f"  [{business.business_id}] Updated: {result['name']}")
                else:
                    print(f"  [{business.business_id}] Still no name found")

            await browser.close()

        await db.commit()
        print("Done.")


async def remove_tennis_courts(business_ids: list[int]):
    """Manually remove business IDs from tennis court list."""
    async with AsyncSessionLocal() as db:
        for bid in business_ids:
            result = await db.execute(
                select(NaverBusiness).where(NaverBusiness.business_id == bid)
            )
            business = result.scalar_one_or_none()
            if business:
                if business.is_tennis:
                    business.is_tennis = False
                    print(f"  [{bid}] Removed: {business.name or 'Unknown'}")
                else:
                    print(f"  [{bid}] Already not marked as tennis")
            else:
                print(f"  [{bid}] Not found in database")
        await db.commit()


async def cleanup_false_positives():
    """Re-check all tennis courts and remove false positives."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(NaverBusiness).where(NaverBusiness.is_tennis == True)
        )
        tennis_courts = result.scalars().all()

        if not tennis_courts:
            print("No tennis courts to check.")
            return

        print(f"Re-checking {len(tennis_courts)} tennis courts for false positives...")

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                viewport={"width": 1280, "height": 800},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                locale="ko-KR",
            )
            page = await context.new_page()

            removed = 0
            kept = 0

            for business in tennis_courts:
                result = await check_business(page, business.business_id)

                if result.get("is_tennis"):
                    # Still detected as tennis - update name if needed
                    if result.get("name") and not business.name:
                        business.name = result["name"]
                    kept += 1
                    print(f"  [{business.business_id}] ✓ {business.name or result.get('name', 'Unknown')}")
                else:
                    # False positive - mark as not tennis
                    business.is_tennis = False
                    removed += 1
                    print(f"  [{business.business_id}] ✗ REMOVED: {business.name or 'Unknown'}")

                await asyncio.sleep(0.5)

            await browser.close()

        await db.commit()
        print(f"\nDone. Kept: {kept}, Removed: {removed}")


async def main():
    parser = argparse.ArgumentParser(description="Discover Naver booking tennis courts")
    parser.add_argument("--start", type=int, help="Starting business ID")
    parser.add_argument("--direction", choices=["forward", "backward"], default="forward")
    parser.add_argument("--max", type=int, help="Maximum IDs to check")
    parser.add_argument("--summary", action="store_true", help="Print summary only")
    parser.add_argument("--refresh", action="store_true", help="Re-check tennis courts with missing names")
    parser.add_argument("--cleanup", action="store_true", help="Re-check all tennis courts and remove false positives")
    parser.add_argument("--remove", type=int, nargs="+", help="Manually remove business IDs from tennis list")
    args = parser.parse_args()

    await init_database()

    if args.summary:
        await print_summary()
        return

    if args.refresh:
        await refresh_missing_names()
        await print_summary()
        return

    if args.cleanup:
        await cleanup_false_positives()
        await print_summary()
        return

    if args.remove:
        await remove_tennis_courts(args.remove)
        await print_summary()
        return

    if not args.start:
        print(f"Known tennis court IDs: {KNOWN_IDS}")
        print("Usage: python discover_naver.py --start <ID> --direction <forward|backward>")
        print("Example: python discover_naver.py --start 210031 --direction backward")
        return

    await discover(args.start, args.direction, args.max)
    await print_summary()


if __name__ == "__main__":
    asyncio.run(main())
