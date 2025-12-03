"""Naver Booking automation service using Playwright."""

import asyncio
import re
from datetime import datetime, date
from dataclasses import dataclass
from playwright.async_api import async_playwright, Browser, Page, BrowserContext
from typing import Optional
import logging

logger = logging.getLogger(__name__)


@dataclass
class TimeSlot:
    """Represents a time slot."""
    hour: int  # 0-23
    available: bool
    label: str  # e.g., "오후 6시"


@dataclass
class AvailabilityResult:
    """Result of checking availability for a date."""
    date: date
    slots: list[TimeSlot]
    checked_at: datetime
    success: bool
    error: str | None = None

    @property
    def available_slots(self) -> list[TimeSlot]:
        """Get only available slots."""
        return [s for s in self.slots if s.available]

    @property
    def has_availability(self) -> bool:
        """Check if any slots are available."""
        return len(self.available_slots) > 0


class NaverBookingService:
    """Service to check Naver Booking availability using Playwright."""

    BOOKING_BASE_URL = "https://booking.naver.com"
    LOGIN_URL = "https://nid.naver.com/nidlogin.login"

    def __init__(self, headless: bool = True):
        self.headless = headless
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._playwright = None

    async def __aenter__(self):
        """Async context manager entry."""
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.stop()

    async def start(self):
        """Start the browser."""
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=self.headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
            ]
        )
        self._context = await self._browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            locale="ko-KR",
        )

    async def stop(self):
        """Stop the browser."""
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    async def check_availability(
        self,
        business_id: str,
        target_date: date,
        target_hours: list[int] | None = None
    ) -> AvailabilityResult:
        """
        Check availability for a specific business and date.

        Args:
            business_id: The business ID from URL (e.g., "217811")
            target_date: Date to check availability for
            target_hours: List of hours to check (e.g., [18, 19, 20] for 6-8PM)

        Returns:
            AvailabilityResult with slot information
        """
        if not self._context:
            raise RuntimeError("Browser not started. Call start() first.")

        if target_hours is None:
            target_hours = list(range(6, 22))  # Default 6AM to 9PM

        page = await self._context.new_page()
        slots = []

        try:
            # Navigate directly to booking calendar page
            url = f"{self.BOOKING_BASE_URL}/booking/10/bizes/{business_id}/items#search"
            logger.info(f"Navigating to {url}")
            await page.goto(url)
            await page.wait_for_load_state("networkidle")
            await page.wait_for_timeout(2000)

            # Wait for calendar to appear
            await page.wait_for_selector('.calendar_body, .time_list', timeout=5000)

            # Navigate to correct month if needed
            await self._navigate_to_month(page, target_date)

            # Click on the target date
            await self._click_date(page, target_date.day)
            await page.wait_for_timeout(1000)

            # Parse time slots
            slots = await self._parse_time_slots(page, target_hours)

            return AvailabilityResult(
                date=target_date,
                slots=slots,
                checked_at=datetime.now(),
                success=True,
            )

        except Exception as e:
            logger.error(f"Error checking availability: {e}")
            return AvailabilityResult(
                date=target_date,
                slots=[],
                checked_at=datetime.now(),
                success=False,
                error=str(e),
            )
        finally:
            await page.close()

    async def _navigate_to_month(self, page: Page, target_date: date):
        """Navigate calendar to the correct month."""
        current_date = datetime.now().date()
        months_diff = (target_date.year - current_date.year) * 12 + (target_date.month - current_date.month)

        if months_diff > 0:
            for _ in range(months_diff):
                next_btn = await page.query_selector('.btn_next:not(.disabled)')
                if next_btn:
                    await next_btn.click()
                    await page.wait_for_timeout(500)
        elif months_diff < 0:
            for _ in range(abs(months_diff)):
                prev_btn = await page.query_selector('.btn_prev:not(.disabled)')
                if prev_btn:
                    await prev_btn.click()
                    await page.wait_for_timeout(500)

    async def _click_date(self, page: Page, day: int):
        """Click on a specific date in the calendar."""
        # Find the calendar_date button with the matching day number
        # Exclude dates that are "unselectable"
        date_buttons = await page.query_selector_all('.calendar_date:not(.unselectable)')

        for btn in date_buttons:
            num_span = await btn.query_selector('.num')
            if num_span:
                text = await num_span.text_content()
                if text and text.strip() == str(day):
                    await btn.click()
                    return

        logger.warning(f"Could not find date button for day {day}")

    async def _parse_time_slots(self, page: Page, target_hours: list[int]) -> list[TimeSlot]:
        """Parse time slots from the modal."""
        slots = []

        # Find all time_item elements
        time_items = await page.query_selector_all('.time_item')

        current_ampm = "오전"  # Track AM/PM

        for item in time_items:
            try:
                # Get the time text
                time_text_el = await item.query_selector('.time_text')
                if not time_text_el:
                    continue

                time_text = await time_text_el.text_content()
                if not time_text:
                    continue

                time_text = time_text.strip()

                # Check for AM/PM indicator
                ampm_el = await item.query_selector('.ampm')
                if ampm_el:
                    ampm_text = await ampm_el.text_content()
                    if ampm_text:
                        current_ampm = ampm_text.strip()

                # Parse hour from text like "6시" or "오후12시"
                hour = self._parse_hour(time_text, current_ampm)
                if hour is None:
                    continue

                # Check if slot is available (not disabled)
                class_attr = await item.get_attribute('class') or ''
                is_available = 'disabled' not in class_attr

                # Build label
                label = f"{current_ampm} {hour}시" if hour < 12 or hour == 12 else f"오후 {hour - 12 if hour > 12 else 12}시"
                if hour < 12 and current_ampm == "오전":
                    label = f"오전 {hour}시"
                elif current_ampm == "오후":
                    label = f"오후 {hour - 12 if hour > 12 else hour}시"

                slots.append(TimeSlot(
                    hour=hour,
                    available=is_available,
                    label=label,
                ))

            except Exception as e:
                logger.debug(f"Error parsing time item: {e}")
                continue

        # Filter by target hours if specified
        if target_hours:
            slots = [s for s in slots if s.hour in target_hours]

        return slots

    def _parse_hour(self, time_text: str, current_ampm: str) -> int | None:
        """Parse hour from Korean time text."""
        # Remove AM/PM prefix if present
        time_text = time_text.replace("오전", "").replace("오후", "").strip()

        # Extract number
        match = re.search(r'(\d+)', time_text)
        if not match:
            return None

        hour = int(match.group(1))

        # Convert to 24-hour format
        if current_ampm == "오후" and hour != 12:
            hour += 12
        elif current_ampm == "오전" and hour == 12:
            hour = 0

        return hour


# Convenience function for one-off checks
async def check_naver_booking(
    business_id: str,
    target_date: date,
    target_hours: list[int] | None = None,
    headless: bool = True,
) -> AvailabilityResult:
    """
    Quick check for availability without managing browser lifecycle.

    Usage:
        result = await check_naver_booking("217811", date(2025, 12, 14), [18, 19, 20])
        if result.has_availability:
            print(f"Available slots: {result.available_slots}")
    """
    async with NaverBookingService(headless=headless) as service:
        return await service.check_availability(business_id, target_date, target_hours)
