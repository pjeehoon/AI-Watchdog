"""Seoul reservation site scraper using DrissionPage for time slot availability."""

import json
import logging
import time
from datetime import datetime, date
from dataclasses import dataclass, field
from typing import Optional

from DrissionPage import ChromiumPage, ChromiumOptions
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.seoul_facility import SeoulFacility, SeoulTimeSlot

logger = logging.getLogger(__name__)


@dataclass
class TimeSlotInfo:
    """Information about a time slot."""
    date: str  # YYYYMMDD
    start_time: str  # HH:MM
    end_time: str  # HH:MM
    unit_seq: str  # Reservation unit sequence ID
    current: int  # Current reservations
    total: int  # Total capacity
    is_available: bool


@dataclass
class FacilityAvailability:
    """Availability data for a facility."""
    svc_id: str
    available_dates: list[str] = field(default_factory=list)  # YYYYMMDD
    time_slots: list[TimeSlotInfo] = field(default_factory=list)
    error: Optional[str] = None


class SeoulScraperService:
    """Service to scrape Seoul reservation site for time slot availability."""

    BASE_URL = "https://yeyak.seoul.go.kr"
    USER_DATA_DIR = "D:\\Git\\Personal\\AI-Watchdog\\chrome_user_data"

    def __init__(self, headless: bool = False, user_data_dir: Optional[str] = None):
        """
        Initialize the scraper.

        Args:
            headless: Whether to run browser headlessly (may trigger bot detection)
            user_data_dir: Chrome user data directory for persistent login
        """
        self.headless = headless
        self.user_data_dir = user_data_dir or self.USER_DATA_DIR
        self._page: Optional[ChromiumPage] = None

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()

    def start(self):
        """Start the browser."""
        options = ChromiumOptions()
        options.set_argument('--lang=ko-KR')
        options.set_argument('--window-size=1400,900')
        options.set_argument('--user-data-dir', self.user_data_dir)

        if self.headless:
            options.headless()

        self._page = ChromiumPage(options)
        logger.info("Browser started")

    def stop(self):
        """Stop the browser."""
        if self._page:
            try:
                self._page.quit()
            except Exception as e:
                logger.debug(f"Error closing browser: {e}")
            self._page = None
        logger.info("Browser stopped")

    def _handle_alert(self, timeout: float = 0.5):
        """Handle any alert with short timeout."""
        try:
            self._page.handle_alert(accept=True, timeout=timeout)
            return True
        except:
            return False

    def _close_popups(self, max_attempts: int = 5):
        """Close any notice/announcement popups."""
        for _ in range(max_attempts):
            try:
                result = self._page.run_js('''
                    var btn = document.querySelector('button.pop_x');
                    if (btn && btn.offsetParent !== null) {
                        btn.click();
                        return true;
                    }
                    return false;
                ''')
                if result:
                    time.sleep(0.1)
                else:
                    break
            except:
                break

    def _click_reservation_button(self) -> bool:
        """Click 예약하기 button to go to reservation form."""
        try:
            clicked = self._page.run_js('''
                var buttons = document.querySelectorAll('a, button');
                for (var btn of buttons) {
                    var text = btn.innerText || '';
                    if (text.includes('예약하기')) {
                        btn.click();
                        return true;
                    }
                }
                return false;
            ''')
            return clicked
        except:
            return False

    def _get_available_dates(self) -> list[str]:
        """Get list of available dates (YYYYMMDD) from calendar."""
        try:
            dates_json = self._page.run_js('''
                var cells = document.querySelectorAll('td.able');
                var dates = [];
                cells.forEach(function(c) {
                    var id = c.id.replace('calendar_', '');
                    if (id.length === 8) dates.push(id);
                });
                return JSON.stringify(dates);
            ''')
            return json.loads(dates_json)
        except:
            return []

    def _get_time_slots_for_date(self, ymd: str) -> list[TimeSlotInfo]:
        """Click a date and parse time slots."""
        slots = []

        try:
            # Use native click (JS click triggers bot detection)
            date_link = self._page.ele(f'css:#cal_{ymd}', timeout=0.5)
            if not date_link:
                return slots

            date_link.click()
            time.sleep(0.1)  # Minimal wait for AJAX

            # Check if redirected (bot detected)
            if 'insertFormReserve.do' not in self._page.url:
                logger.warning(f"Redirected after clicking date {ymd}")
                return slots

            # Parse time slots
            slots_json = self._page.run_js('''
                var slots = [];
                var items = document.querySelectorAll('#useUnit li a.rsv_unit_seq_row');
                items.forEach(function(a) {
                    var text = a.innerText || '';
                    var match = text.match(/\\((\\d+)\\/(\\d+)\\)/);
                    var current = match ? parseInt(match[1]) : 0;
                    var total = match ? parseInt(match[2]) : 0;

                    slots.push({
                        unit_seq: a.getAttribute('data-rsv-unit-seq') || '',
                        start_time: a.getAttribute('data-start-hm') || '',
                        end_time: a.getAttribute('data-end-hm') || '',
                        date: a.getAttribute('data-use-de') || '',
                        current: current,
                        total: total
                    });
                });
                return JSON.stringify(slots);
            ''')

            for slot_data in json.loads(slots_json):
                slots.append(TimeSlotInfo(
                    date=slot_data['date'] or ymd,
                    start_time=slot_data['start_time'],
                    end_time=slot_data['end_time'],
                    unit_seq=slot_data['unit_seq'],
                    current=slot_data['current'],
                    total=slot_data['total'],
                    is_available=slot_data['current'] < slot_data['total'],
                ))

        except Exception as e:
            logger.debug(f"Error getting slots for {ymd}: {e}")

        return slots

    def get_facility_availability(self, svc_id: str) -> FacilityAvailability:
        """
        Get availability for a single facility.

        Args:
            svc_id: Service ID of the facility

        Returns:
            FacilityAvailability with dates and time slots
        """
        if not self._page:
            raise RuntimeError("Browser not started")

        result = FacilityAvailability(svc_id=svc_id)

        try:
            # Step 1: Go to facility page
            url = f"{self.BASE_URL}/web/reservation/selectReservView.do?rsv_svc_id={svc_id}"
            self._page.get(url)

            # Handle duplicate login alert
            self._handle_alert(timeout=0.5)

            # Check if blocked
            if "ipRedirect" in self._page.url or "threat" in self._page.url.lower():
                result.error = "Bot detection triggered"
                return result

            # Close popups
            self._close_popups()

            # Step 2: Click 예약하기 button
            if not self._click_reservation_button():
                result.error = "예약하기 button not found"
                return result

            # Handle alert after clicking
            self._handle_alert(timeout=0.5)

            # Wait for calendar
            calendar = self._page.ele('css:#calendar', timeout=3)
            if not calendar:
                result.error = "Calendar not found"
                return result

            # Step 3: Get available dates
            result.available_dates = self._get_available_dates()

            if not result.available_dates:
                return result

            # Step 4: Get time slots for each available date
            for ymd in result.available_dates:
                slots = self._get_time_slots_for_date(ymd)
                result.time_slots.extend(slots)

                # Check if we got redirected (bot detection)
                if 'insertFormReserve.do' not in self._page.url:
                    result.error = "Bot detection during slot collection"
                    break

        except Exception as e:
            result.error = str(e)
            logger.error(f"Error scraping {svc_id}: {e}")

        return result

    def get_multiple_facilities(
        self,
        svc_ids: list[str],
        delay_between: float = 1.0,
    ) -> dict[str, FacilityAvailability]:
        """
        Get availability for multiple facilities.

        Args:
            svc_ids: List of service IDs to check
            delay_between: Delay between facilities (seconds)

        Returns:
            Dict mapping svc_id to FacilityAvailability
        """
        results = {}

        for i, svc_id in enumerate(svc_ids):
            logger.info(f"Scraping facility {i+1}/{len(svc_ids)}: {svc_id}")

            try:
                results[svc_id] = self.get_facility_availability(svc_id)

                avail = results[svc_id]
                available_slots = [s for s in avail.time_slots if s.is_available]
                logger.info(
                    f"  {len(avail.available_dates)} dates, "
                    f"{len(available_slots)} available slots"
                    f"{' (ERROR: ' + avail.error + ')' if avail.error else ''}"
                )

                # Delay between facilities to avoid detection
                if i < len(svc_ids) - 1:
                    time.sleep(delay_between)

            except Exception as e:
                logger.error(f"Error scraping {svc_id}: {e}")
                results[svc_id] = FacilityAvailability(svc_id=svc_id, error=str(e))

        return results


async def scrape_and_save_availability(
    db: AsyncSession,
    svc_ids: list[str],
    headless: bool = False,
) -> dict:
    """
    Scrape and save availability for multiple facilities.

    Args:
        db: Database session
        svc_ids: List of service IDs to check
        headless: Whether to run browser headlessly

    Returns:
        Stats dict
    """
    stats = {
        "facilities_checked": 0,
        "facilities_with_availability": 0,
        "total_slots_saved": 0,
        "errors": 0,
    }

    with SeoulScraperService(headless=headless) as scraper:
        results = scraper.get_multiple_facilities(svc_ids)

        for svc_id, availability in results.items():
            stats["facilities_checked"] += 1

            if availability.error:
                stats["errors"] += 1
                continue

            # Get facility from DB
            facility_result = await db.execute(
                select(SeoulFacility).where(SeoulFacility.svc_id == svc_id)
            )
            facility = facility_result.scalar_one_or_none()

            if not facility:
                logger.warning(f"Facility not found in DB: {svc_id}")
                continue

            # Delete old slots for this facility
            await db.execute(
                delete(SeoulTimeSlot).where(SeoulTimeSlot.facility_id == facility.id)
            )

            # Save new slots
            available_slots = [s for s in availability.time_slots if s.is_available]
            if available_slots:
                stats["facilities_with_availability"] += 1

            for slot in availability.time_slots:
                # Parse hour/minute from start_time
                try:
                    hour, minute = map(int, slot.start_time.split(':'))
                except:
                    continue

                # Parse date
                try:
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
                stats["total_slots_saved"] += 1

        await db.commit()

    return stats
