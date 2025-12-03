"""Job scheduler for periodic availability checks."""

import asyncio
from datetime import datetime, timedelta
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import logging

from app.database import AsyncSessionLocal
from app.models import Watch, WatchStatus
from app.services.naver_booking import NaverBookingService
from app.services.notifier import NotificationService

logger = logging.getLogger(__name__)


class WatchScheduler:
    """Scheduler that runs periodic checks for all active watches."""

    def __init__(self):
        self.scheduler = AsyncIOScheduler()
        self._browser_service: NaverBookingService | None = None
        self._notifier = NotificationService()

    async def start(self):
        """Start the scheduler."""
        # Start browser service (reuse for all checks)
        self._browser_service = NaverBookingService(headless=True)
        await self._browser_service.start()

        # Add the main job that checks all watches
        self.scheduler.add_job(
            self._check_all_watches,
            IntervalTrigger(minutes=1),  # Run every minute, filter by individual watch intervals
            id="check_watches",
            name="Check all active watches",
            replace_existing=True,
        )

        self.scheduler.start()
        logger.info("Watch scheduler started")

    async def stop(self):
        """Stop the scheduler."""
        self.scheduler.shutdown(wait=True)
        if self._browser_service:
            await self._browser_service.stop()
        logger.info("Watch scheduler stopped")

    async def _check_all_watches(self):
        """Check all active watches that are due for checking."""
        async with AsyncSessionLocal() as session:
            # Get all active watches
            result = await session.execute(
                select(Watch).where(Watch.status == WatchStatus.ACTIVE)
            )
            watches = result.scalars().all()

            for watch in watches:
                try:
                    await self._check_single_watch(session, watch)
                except Exception as e:
                    logger.error(f"Error checking watch {watch.id}: {e}")

            await session.commit()

    async def _check_single_watch(self, session: AsyncSession, watch: Watch):
        """Check a single watch and notify if conditions are met."""
        now = datetime.utcnow()

        # Check if it's time to check this watch
        if watch.last_checked_at:
            next_check_time = watch.last_checked_at + timedelta(minutes=watch.check_interval_minutes)
            if now < next_check_time:
                return  # Not time yet

        logger.info(f"Checking watch {watch.id}: {watch.name}")

        # Determine which date(s) to check
        dates_to_check = self._get_dates_to_check(watch)

        for target_date in dates_to_check:
            if not watch.should_check_date(target_date):
                continue

            # Check availability
            result = await self._browser_service.check_availability(
                business_id=watch.business_id,
                target_date=target_date.date() if isinstance(target_date, datetime) else target_date,
                target_hours=watch.get_target_hours(),
            )

            # Update watch with result
            watch.last_checked_at = now
            watch.last_result = {
                "date": str(target_date),
                "success": result.success,
                "available_count": len(result.available_slots),
                "slots": [{"hour": s.hour, "available": s.available} for s in result.slots],
                "error": result.error,
            }

            # Notify if availability found
            if result.has_availability:
                await self._notify_availability(watch, result)

    def _get_dates_to_check(self, watch: Watch) -> list[datetime]:
        """Get list of dates to check for a watch."""
        dates = []
        now = datetime.utcnow()

        if watch.target_date:
            # Specific date watch
            if watch.target_date >= now:
                dates.append(watch.target_date)
        elif watch.target_days:
            # Day-of-week watch: check next 2 weeks
            for i in range(14):
                check_date = now + timedelta(days=i)
                if check_date.weekday() in watch.target_days:
                    dates.append(check_date)
        else:
            # No specific criteria: check next 7 days
            for i in range(7):
                dates.append(now + timedelta(days=i))

        return dates

    async def _notify_availability(self, watch: Watch, result):
        """Send notification when availability is found."""
        # Don't spam - check if we've notified recently
        if watch.notified_at:
            cooldown = timedelta(minutes=30)  # Don't notify more than once per 30 min
            if datetime.utcnow() - watch.notified_at < cooldown:
                logger.info(f"Skipping notification for watch {watch.id} - cooldown")
                return

        # Build notification message
        available_hours = [s.label for s in result.available_slots]
        message = (
            f"🎾 {watch.name}\n"
            f"Available on {result.date}!\n"
            f"Times: {', '.join(available_hours)}\n"
            f"Book now: {watch.booking_url}"
        )

        # Send notification
        await self._notifier.notify_user(watch.user_id, "Slot Available!", message)

        # Update notification tracking
        watch.notified_at = datetime.utcnow()
        watch.notification_count += 1
        watch.status = WatchStatus.TRIGGERED

        logger.info(f"Notification sent for watch {watch.id}")


# Global scheduler instance
_scheduler: WatchScheduler | None = None


async def get_scheduler() -> WatchScheduler:
    """Get or create the global scheduler instance."""
    global _scheduler
    if _scheduler is None:
        _scheduler = WatchScheduler()
    return _scheduler


async def start_scheduler():
    """Start the global scheduler."""
    scheduler = await get_scheduler()
    await scheduler.start()


async def stop_scheduler():
    """Stop the global scheduler."""
    global _scheduler
    if _scheduler:
        await _scheduler.stop()
        _scheduler = None
