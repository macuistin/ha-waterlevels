"""Client for SMHI's open hydrological observations (Sweden).

Everything that talks to SMHI or parses its JSON lives here, so it can be tested without
Home Assistant. The parse_* functions are pure. SMHI publishes the data under CC BY 4.0 and
asks that it is credited, so every entity carries the attribution.
Only the discharge (every 15 minutes) is read: SMHI's water levels are daily values of a
handful of large lakes, and its river temperatures have no active station.
"""

from __future__ import annotations

from datetime import UTC, datetime
import math
from typing import Any

import aiohttp

from ...api import Reading, StationNotFound
from ...const import SMHI_URL
from ...country import get_json

# SMHI's parameter for a discharge sampled every 15 minutes, in m³/s
DISCHARGE_PARAMETER = 2
# A station whose newest reading is older than this is treated as not reporting
SILENT_AFTER_DAYS = 7


def _number(raw: object) -> float | None:
    if isinstance(raw, bool) or not isinstance(raw, int | float) or not math.isfinite(raw):
        return None
    return float(raw)


def parse_stations(payload: object) -> list[dict[str, Any]]:
    """Parse the station list. Only stations in service with a position are kept."""
    items = payload.get("station") if isinstance(payload, dict) else None
    found = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict) or item.get("active") is not True:
            continue
        lat, lon = _number(item.get("latitude")), _number(item.get("longitude"))
        key = item.get("key")
        if lat is None or lon is None or not isinstance(key, str) or not key:
            continue
        found.append(
            {
                "station": key,
                "name": str(item.get("name") or key).strip().title(),
                "river": str(item.get("catchmentName") or "").strip().title(),
                "latitude": lat,
                "longitude": lon,
            }
        )
    return found


def parse_readings(payload: object) -> list[Reading]:
    """Parse a station's values into readings in m³/s, oldest first."""
    items = payload.get("value") if isinstance(payload, dict) else None
    readings = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        value, millis = _number(item.get("value")), _number(item.get("date"))
        if value is not None and millis is not None:
            readings.append(Reading(datetime.fromtimestamp(millis / 1000, UTC), value))
    return sorted(readings, key=lambda r: r.time)


class SmhiApi:
    """Async access to SMHI's discharge observations."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def stations(self) -> list[dict[str, Any]]:
        """Every discharge station in service."""
        url = f"{SMHI_URL}/parameter/{DISCHARGE_PARAMETER}.json"
        return parse_stations(await get_json(self._session, url))

    async def readings(self, station: str) -> list[Reading]:
        """A station's discharge of the last day, every 15 minutes."""
        base = f"{SMHI_URL}/parameter/{DISCHARGE_PARAMETER}/station/{station}"
        url = f"{base}/period/latest-day/data.json"
        return parse_readings(await get_json(self._session, url))

    async def check(self, station: str, now: datetime) -> None:
        """Raise StationNotFound unless the station has a reading in the last week."""
        readings = await self.readings(station)
        if (
            not readings
            or now.timestamp() - readings[-1].time.timestamp() > SILENT_AFTER_DAYS * 86400
        ):
            raise StationNotFound(f"No recent readings for station {station}")
