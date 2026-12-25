"""Client for Swiss river and lake data (FOEN / BAFU) through the Existenz API.

Everything that talks to Existenz or parses its JSON lives here, so it can be tested without
Home Assistant. The parse_* functions are pure. Existenz is an unofficial, free API for
public and non-commercial use that mirrors the Federal Office for the Environment's
hydrological data, ten-minute readings of about 230 stations. It asks apps to say who they are.
"""

from __future__ import annotations

from datetime import UTC, datetime
import math
from typing import Any

import aiohttp

from ...api import Reading, StationNotFound
from ...const import EXISTENZ_URL
from ...country import get_json

PARAMS: dict[str, str | int] = {"app": "water_levels"}
# What Existenz calls each parameter, the sensor it fills, and what turns its unit into ours.
# A height is metres above sea level, or a staff gauge reading where only that is published.
MEASURES = {
    "height": ("0001", 1.0),
    "height_abs": ("0001", 1.0),
    "flow": ("discharge", 1.0),
    "flow_ls": ("discharge", 0.001),
    "temperature": ("water_temperature", 1.0),
    "oxygen": ("oxygen", 1.0),
    "acidity": ("ph", 1.0),
    "conductivity": ("conductivity", 1.0),
}
# A parameter that is a better source for a sensor than another that fills it
PREFERRED = {"height", "flow"}
# A station whose newest reading is older than this is treated as not reporting
SILENT_AFTER_DAYS = 7


def _number(raw: object) -> float | None:
    if isinstance(raw, bool) or not isinstance(raw, int | float) or not math.isfinite(raw):
        return None
    return float(raw)


def parse_stations(payload: object) -> list[dict[str, Any]]:
    """Parse the station list. A station without a position is left out."""
    locations = payload.get("payload") if isinstance(payload, dict) else None
    found = []
    for key, item in locations.items() if isinstance(locations, dict) else []:
        details = item.get("details") if isinstance(item, dict) else None
        if not isinstance(details, dict):
            continue
        lat, lon = _number(details.get("lat")), _number(details.get("lon"))
        if lat is None or lon is None:
            continue
        found.append(
            {
                "station": str(key),
                "name": str(details.get("name") or key).strip(),
                "water_body": str(details.get("water-body-name") or "").strip(),
                "water_body_type": str(details.get("water-body-type") or ""),
                "latitude": lat,
                "longitude": lon,
            }
        )
    return found


def parse_latest(payload: object) -> dict[str, dict[str, Reading]]:
    """Parse the latest values into {station: {sensor key: reading}}.

    Where a station has both a height above sea level and a staff gauge reading, or a flow
    in m³/s and in l/s, the first is used.
    """
    items = payload.get("payload") if isinstance(payload, dict) else None
    chosen: dict[str, dict[str, tuple[bool, Reading]]] = {}
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict) or item.get("par") not in MEASURES:
            continue
        value, seconds = _number(item.get("val")), _number(item.get("timestamp"))
        if value is None or seconds is None or not item.get("loc"):
            continue
        key, factor = MEASURES[item["par"]]
        reading = Reading(datetime.fromtimestamp(seconds, UTC), round(value * factor, 4))
        mine = chosen.setdefault(str(item["loc"]), {})
        if key not in mine or (item["par"] in PREFERRED and not mine[key][0]):
            mine[key] = (item["par"] in PREFERRED, reading)
    return {
        station: {key: reading for key, (_, reading) in found.items()}
        for station, found in chosen.items()
    }


class ExistenzApi:
    """Async access to Swiss hydrological data through Existenz."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def stations(self) -> list[dict[str, Any]]:
        """Every station in the list."""
        return parse_stations(await get_json(self._session, f"{EXISTENZ_URL}/locations", PARAMS))

    async def latest(self) -> dict[str, dict[str, Reading]]:
        """The newest value of every parameter of every station, in one request."""
        return parse_latest(await get_json(self._session, f"{EXISTENZ_URL}/latest", PARAMS))

    async def sensors(self, station: str, now: datetime) -> list[str]:
        """Which sensors a station has. Raises StationNotFound when it has no recent value."""
        mine = (await self.latest()).get(station, {})
        recent = [
            key
            for key, reading in mine.items()
            if now.timestamp() - reading.time.timestamp() <= SILENT_AFTER_DAYS * 86400
        ]
        if not {"0001", "discharge"} & set(recent):
            raise StationNotFound(f"No recent readings for station {station}")
        return recent
