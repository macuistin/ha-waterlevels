"""Client for Welsh river levels from Natural Resources Wales (NRW).

Everything that talks to api.naturalresources.wales or parses its JSON lives here, so it can
be tested without Home Assistant. The parse_* functions are pure. The service needs the
user's own subscription key, sent as `Ocp-Apim-Subscription-Key`, and its StationData call
returns every station with its latest reading, so one request serves them all. It was written
from the field names another open Home Assistant integration reads, and has never been run
against the live service by this one, because that needs a key.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from http import HTTPStatus
import math
from typing import Any

import aiohttp

from ...api import Reading, StationNotFound, WaterlevelAuthError, WaterlevelError, parse_time
from ...const import NRW_KEY_HEADER, NRW_URL
from ...country import TIMEOUT

# The name NRW gives a river gauge's level parameter, which is in metres
LEVEL_PARAMETER = "River Level"
# A station with no reading newer than this is left out
SILENT_AFTER_DAYS = 7


def _number(raw: object) -> float | None:
    """A number NRW sends as a number or as text."""
    if isinstance(raw, bool):
        return None
    if isinstance(raw, str):
        try:
            raw = float(raw)
        except ValueError:
            return None
    if not isinstance(raw, int | float) or not math.isfinite(raw):
        return None
    return float(raw)


def parse_stations(payload: object, now: datetime | None = None) -> list[dict[str, Any]]:
    """Parse the station list into the stations with a river level and a position.

    Each has its newest `reading` (None if it has no usable one). With `now`, a station whose
    reading is older than a week, or that has none, is left out.
    """
    found: list[dict[str, Any]] = []
    for item in payload if isinstance(payload, list) else []:
        if not isinstance(item, dict) or item.get("stationId") is None:
            continue
        level = next(
            (
                p
                for p in item.get("parameters") or []
                if isinstance(p, dict) and p.get("paramNameEN") == LEVEL_PARAMETER
            ),
            None,
        )
        coords = item.get("coordinates")
        lat = _number(coords.get("latitude")) if isinstance(coords, dict) else None
        lon = _number(coords.get("longitude")) if isinstance(coords, dict) else None
        if level is None or lat is None or lon is None:
            continue
        value = _number(level.get("latestValue"))
        time = parse_time(str(level.get("latestTime") or ""))
        reading = Reading(time, round(value, 4)) if value is not None and time else None
        if now is not None and (
            reading is None or reading.time < now - timedelta(days=SILENT_AFTER_DAYS)
        ):
            continue
        station = str(item["stationId"])
        found.append(
            {
                "station": station,
                "name": str(item.get("titleEn") or station).strip(),
                "latitude": lat,
                "longitude": lon,
                "reading": reading,
            }
        )
    return sorted(found, key=lambda s: s["station"])


class NrwApi:
    """Async access to NRW's station data with the user's key."""

    def __init__(self, session: aiohttp.ClientSession, key: Callable[[], str]) -> None:
        self._session = session
        self._key = key

    async def _stations_payload(self) -> Any:
        """The raw station list.

        A 401 means the key is wrong, so it raises WaterlevelAuthError. A 403 is the
        subscription's call quota being used up, which a new key doesn't fix, so it is an
        ordinary WaterlevelError.
        """
        url = f"{NRW_URL}/StationData"
        headers = {NRW_KEY_HEADER: self._key()}
        try:
            async with self._session.get(url, headers=headers, timeout=TIMEOUT) as response:
                if response.status == HTTPStatus.UNAUTHORIZED:
                    raise WaterlevelAuthError(f"The key was refused by {url}")
                response.raise_for_status()
                return await response.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise WaterlevelError(f"Error fetching {url}: {err}") from err

    async def check_key(self) -> None:
        """Ask for the station list, which any valid subscription may read."""
        await self._stations_payload()

    async def stations(self, now: datetime | None = None) -> list[dict[str, Any]]:
        """Every river station, with its newest reading."""
        return parse_stations(await self._stations_payload(), now)

    async def station(self, station: str) -> dict[str, Any]:
        """One station. Raises StationNotFound if it has no recent level."""
        for item in await self.stations():
            if item["station"] == station and item["reading"] is not None:
                return item
        raise StationNotFound(f"No recent readings for station {station}")
