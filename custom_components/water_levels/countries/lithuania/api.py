"""Client for the Lithuanian Hydrometeorological Service's (LHMT) hydrology API.

Everything that talks to api.meteo.lt or parses its JSON lives here, so it can be tested
without Home Assistant. The parse_* functions are pure. The service asks that its data
credits it, allows 180 requests a minute and publishes hourly readings in centimetres.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime
import math
from typing import Any

import aiohttp

from ...api import Reading, StationNotFound, parse_time
from ...const import LHMT_URL
from ...country import get_json

# A station whose newest reading is older than this is treated as not reporting
SILENT_AFTER_DAYS = 7
# What the service calls a gauge ("vandens matavimo stotis"), left off its name
NAME_SUFFIX = " VMS"


def _number(raw: object) -> float | None:
    if isinstance(raw, bool) or not isinstance(raw, int | float) or not math.isfinite(raw):
        return None
    return float(raw)


def parse_stations(payload: object) -> list[dict[str, Any]]:
    """Parse the station list. A station without a position is left out.

    Two gauges can share a name on different waters, so a repeated name gets its water
    body in brackets.
    """
    found: list[dict[str, Any]] = []
    for item in payload if isinstance(payload, list) else []:
        coords = item.get("coordinates") if isinstance(item, dict) else None
        if not isinstance(coords, dict) or not item.get("code"):
            continue
        lat, lon = _number(coords.get("latitude")), _number(coords.get("longitude"))
        if lat is None or lon is None:
            continue
        code = str(item["code"])
        found.append(
            {
                "station": code,
                "name": str(item.get("name") or code).removesuffix(NAME_SUFFIX).strip(),
                "river": str(item.get("waterBody") or ""),
                "latitude": lat,
                "longitude": lon,
            }
        )
    repeated = {name for name, count in Counter(s["name"] for s in found).items() if count > 1}
    for station in found:
        if station["name"] in repeated and station["river"]:
            station["name"] = f"{station['name']} ({station['river']})"
    return found


def parse_observations(payload: object) -> dict[str, list[Reading]]:
    """Parse a station's latest observations into {"level": m, "temperature": °C}.

    Each is oldest first. The service measures levels in centimetres, and leaves out the
    water temperature while there is ice.
    """
    items = payload.get("observations") if isinstance(payload, dict) else None
    series: dict[str, list[Reading]] = {"level": [], "temperature": []}
    for item in items if isinstance(items, list) else []:
        time = (
            parse_time(str(item.get("observationTimeUtc", ""))) if isinstance(item, dict) else None
        )
        if time is None:
            continue
        if (level := _number(item.get("waterLevel"))) is not None:
            series["level"].append(Reading(time, round(level / 100, 4)))
        if (temperature := _number(item.get("waterTemperature"))) is not None:
            series["temperature"].append(Reading(time, temperature))
    return {key: sorted(readings, key=lambda r: r.time) for key, readings in series.items()}


class LhmtApi:
    """Async access to LHMT's hydrology observations."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def stations(self) -> list[dict[str, Any]]:
        """Every gauge in the service's list."""
        return parse_stations(await get_json(self._session, LHMT_URL))

    async def readings(self, station: str) -> dict[str, list[Reading]]:
        """A station's last day of hourly readings."""
        url = f"{LHMT_URL}/{station}/observations/measured/latest"
        return parse_observations(await get_json(self._session, url))

    async def sensors(self, station: str, now: datetime) -> list[str]:
        """Which sensors a station has: "0001" (level) and "water_temperature".

        Raises StationNotFound when it has no recent level.
        """
        latest = await self.readings(station)
        level = latest["level"]
        if not level or now.timestamp() - level[-1].time.timestamp() > SILENT_AFTER_DAYS * 86400:
            raise StationNotFound(f"No recent readings for station {station}")
        return ["0001"] + (["water_temperature"] if latest["temperature"] else [])
