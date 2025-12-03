"""Seoul reservation data sync service using Open API."""

import asyncio
import logging
from datetime import datetime
from typing import Optional

import aiohttp
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.seoul_facility import SeoulFacility

logger = logging.getLogger(__name__)


class SeoulSyncService:
    """Service to sync Seoul public reservation data from Open API."""

    API_BASE = "http://openAPI.seoul.go.kr:8088"
    API_KEY = "5055477955706a65383548537a774f"  # TODO: Move to settings
    PAGE_SIZE = 1000

    def __init__(self, db: AsyncSession):
        self.db = db

    async def sync_all_facilities(self, facility_type: str = "테니스장") -> dict:
        """
        Sync all facilities of a given type from Seoul Open API.

        Args:
            facility_type: Type of facility to sync (default: 테니스장)

        Returns:
            Dict with sync statistics
        """
        logger.info(f"Starting sync for facility type: {facility_type}")

        stats = {
            "total": 0,
            "created": 0,
            "updated": 0,
            "errors": 0,
        }

        try:
            # Fetch all sports facilities from API
            facilities = await self._fetch_all_facilities()

            # Filter by type
            filtered = [
                f for f in facilities
                if facility_type in f.get("MINCLASSNM", "") or facility_type in f.get("SVCNM", "")
            ]

            stats["total"] = len(filtered)
            logger.info(f"Found {len(filtered)} {facility_type} facilities")

            # Upsert each facility
            for facility_data in filtered:
                try:
                    created = await self._upsert_facility(facility_data)
                    if created:
                        stats["created"] += 1
                    else:
                        stats["updated"] += 1
                except Exception as e:
                    logger.error(f"Error upserting facility {facility_data.get('SVCID')}: {e}")
                    stats["errors"] += 1

            await self.db.commit()
            logger.info(f"Sync completed: {stats}")

        except Exception as e:
            logger.error(f"Sync failed: {e}")
            await self.db.rollback()
            raise

        return stats

    async def _fetch_all_facilities(self) -> list[dict]:
        """Fetch all sports facilities from API with pagination."""
        all_facilities = []
        start = 1

        async with aiohttp.ClientSession() as session:
            while True:
                end = start + self.PAGE_SIZE - 1
                url = f"{self.API_BASE}/{self.API_KEY}/json/ListPublicReservationSport/{start}/{end}/"

                async with session.get(url) as response:
                    data = await response.json()

                    if "ListPublicReservationSport" not in data:
                        break

                    rows = data["ListPublicReservationSport"].get("row", [])
                    if not rows:
                        break

                    all_facilities.extend(rows)
                    total_count = data["ListPublicReservationSport"].get("list_total_count", 0)

                    logger.debug(f"Fetched {len(rows)} facilities ({len(all_facilities)}/{total_count})")

                    if len(all_facilities) >= total_count:
                        break

                    start = end + 1

        return all_facilities

    async def _upsert_facility(self, data: dict) -> bool:
        """
        Insert or update a facility.

        Returns:
            True if created, False if updated
        """
        svc_id = data.get("SVCID")

        # Check if exists
        result = await self.db.execute(
            select(SeoulFacility).where(SeoulFacility.svc_id == svc_id)
        )
        facility = result.scalar_one_or_none()

        if facility:
            # Update existing
            self._update_facility_from_api(facility, data)
            return False
        else:
            # Create new
            facility = SeoulFacility(svc_id=svc_id)
            self._update_facility_from_api(facility, data)
            self.db.add(facility)
            return True

    def _update_facility_from_api(self, facility: SeoulFacility, data: dict):
        """Update facility fields from API data."""
        facility.svc_name = data.get("SVCNM", "")
        facility.category = data.get("MAXCLASSNM", "")
        facility.subcategory = data.get("MINCLASSNM", "")
        facility.status = data.get("SVCSTATNM", "")
        facility.payment_type = data.get("PAYATNM", "")
        facility.place_name = data.get("PLACENM", "")
        facility.district = data.get("AREANM", "")

        # Parse coordinates
        try:
            facility.latitude = float(data.get("Y", 0))
            facility.longitude = float(data.get("X", 0))
        except (ValueError, TypeError):
            pass

        facility.open_time = data.get("V_MIN", "")
        facility.close_time = data.get("V_MAX", "")
        facility.service_url = data.get("SVCURL", "")
        facility.image_url = data.get("IMGURL", "")
        facility.phone = data.get("TELNO", "")

        # Parse dates
        facility.service_start = self._parse_datetime(data.get("SVCOPNBGNDT"))
        facility.service_end = self._parse_datetime(data.get("SVCOPNENDDT"))
        facility.receipt_start = self._parse_datetime(data.get("RCPTBGNDT"))
        facility.receipt_end = self._parse_datetime(data.get("RCPTENDDT"))

        # Reservation rules
        try:
            facility.rev_std_day = int(data.get("REVSTDDAY", 0))
        except (ValueError, TypeError):
            facility.rev_std_day = 0
        facility.rev_std_day_name = data.get("REVSTDDAYNM", "")

        facility.detail_content = data.get("DTLCONT", "")[:5000] if data.get("DTLCONT") else ""
        facility.last_synced = datetime.utcnow()

    def _parse_datetime(self, dt_str: Optional[str]) -> Optional[datetime]:
        """Parse datetime string from API."""
        if not dt_str:
            return None
        try:
            # Format: "2024-12-01 00:00:00.0"
            return datetime.strptime(dt_str.split(".")[0], "%Y-%m-%d %H:%M:%S")
        except (ValueError, AttributeError):
            return None

    async def get_available_facilities(
        self,
        facility_type: str = "테니스장",
        districts: list[str] | None = None,
    ) -> list[SeoulFacility]:
        """
        Get facilities that are currently accepting reservations.

        Args:
            facility_type: Type of facility
            districts: Optional list of districts to filter

        Returns:
            List of available facilities
        """
        query = select(SeoulFacility).where(
            SeoulFacility.subcategory == facility_type,
            SeoulFacility.status == "접수중",
        )

        if districts:
            query = query.where(SeoulFacility.district.in_(districts))

        result = await self.db.execute(query.order_by(SeoulFacility.district, SeoulFacility.place_name))
        return list(result.scalars().all())


# Convenience function
async def sync_seoul_facilities(db: AsyncSession, facility_type: str = "테니스장") -> dict:
    """Quick sync function for scheduler."""
    service = SeoulSyncService(db)
    return await service.sync_all_facilities(facility_type)
