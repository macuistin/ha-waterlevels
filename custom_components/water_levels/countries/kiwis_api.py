"""What every KiWIS service has in common, as Flanders and Wallonia each publish through one.

A station is a set of time series, one for each measurement. The parse_* functions are pure.
"""

from __future__ import annotations

from datetime import UTC, datetime
import math
from typing import Any

import aiohttp

from ..api import Reading, StationNotFound, parse_time
from ..publisher_client import get_json

# Every KiWIS request names the service, so they share these
BASE_PARAMS: dict[str, str | int] = {
    "service": "kisters",
    "type": "queryServices",
    "format": "json",
}
# A station whose newest reading is older than this is left out of the list
SILENT_AFTER_DAYS = 7
# How much recent record is read for a station's newest value and its trend
READ_PERIOD = "PT3H"
LEVEL_KEY = "0001"


def to_number(raw: object) -> float | None:
    if isinstance(raw, bool) or not isinstance(raw, int | float) or not math.isfinite(raw):
        return None
    return float(raw)


def to_float(raw: object) -> float | None:
    """A number the service sent as text."""
    try:
        return to_number(float(str(raw)))
    except ValueError:
        return None


def to_utc(raw: object) -> datetime | None:
    parsed = parse_time(str(raw or ""))
    return parsed.astimezone(UTC) if parsed else None


def table_rows(payload: object) -> list[dict[str, str]]:
    """The service's table (a header row, then rows) as one dict a row."""
    if not isinstance(payload, list) or not payload or not isinstance(payload[0], list):
        return []
    header = [str(name) for name in payload[0]]
    return [
        dict(zip(header, [str(cell) for cell in row], strict=False))
        for row in payload[1:]
        if isinstance(row, list)
    ]


def parse_values(payload: object) -> dict[int, list[Reading]]:
    """Parse the time series values into {time series id: readings, oldest first}."""
    found: dict[int, list[Reading]] = {}
    for item in payload if isinstance(payload, list) else []:
        if not isinstance(item, dict):
            continue
        try:
            ts_id = int(item["ts_id"])
        except (KeyError, TypeError, ValueError):
            continue
        readings: dict[datetime, float] = {}
        for row in item.get("data") or []:
            if (
                isinstance(row, list)
                and len(row) >= 2
                and (time := to_utc(row[0])) is not None
                and (value := to_number(row[1])) is not None
            ):
                readings[time] = value
        found[ts_id] = [Reading(time, value) for time, value in sorted(readings.items())]
    return found


class KiwisClient:
    """Async access to a KiWIS service, which Flanders and Wallonia both publish."""

    url: str
    datasource: int

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def _get(self, request: str, **params: str | int) -> Any:
        return await get_json(
            self._session,
            self.url,
            {**BASE_PARAMS, "datasource": self.datasource, "request": request, **params},
        )

    async def readings(
        self, series: dict[str, int], period: str = READ_PERIOD
    ) -> dict[str, list[Reading]]:
        """The recent readings of each of a station's sensors, oldest first."""
        payload = await self._get(
            "getTimeseriesValues",
            ts_id=",".join(str(ts_id) for ts_id in series.values()),
            period=period,
            returnfields="Timestamp,Value",
        )
        values = parse_values(payload)
        return {key: values.get(ts_id, []) for key, ts_id in series.items()}

    async def sensors(self, series: dict[str, int]) -> dict[str, int]:
        """The series of a station that have recent readings.

        Raises StationNotFound when the station has no recent level.
        """
        recent = await self.readings(series, f"P{SILENT_AFTER_DAYS}D")
        have = {key: ts_id for key, ts_id in series.items() if recent[key]}
        if LEVEL_KEY not in have:
            raise StationNotFound("No recent level readings for this station")
        return have
