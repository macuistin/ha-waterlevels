"""Switzerland's oxygen, pH, conductivity and turbidity, which only Existenz gives.

The FOEN's own open data, which the service reads, has the level, the discharge and the water
temperature. Existenz is an unofficial copy of the FOEN's site, free for public and
non-commercial use. A user may read it, but the service may not pass it on. One request gives the
newest values of every station.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
import math
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from ..api import Reading
from ..const import WATER_LEVEL
from ..publisher_client import get_json

EXISTENZ_URL = "https://api.existenz.ch/apiv1/hydro"
# Existenz asks each app to say which it is
PARAMS: dict[str, str | int] = {"app": "water_levels"}
# The FOEN measures every 10 minutes
KEPT_FOR = timedelta(minutes=10)
LITRES_IN_A_CUBIC_METRE = 1000
# Our sensor for each parameter, and by what its value is divided. Of two that fill one sensor,
# the first is used: a height above sea level goes before one on the gauge's own staff
MEASURES = {
    "height": (WATER_LEVEL, 1),
    "height_abs": (WATER_LEVEL, 1),
    "flow": ("discharge", 1),
    "flow_ls": ("discharge", LITRES_IN_A_CUBIC_METRE),
    "temperature": ("water_temperature", 1),
    "oxygen": ("oxygen", 1),
    "acidity": ("ph", 1),
    "conductivity": ("conductivity", 1),
    "turbidity": ("backscatter_turbidity", 1),
}
DECIMALS = 4


def _number(raw: object) -> float | None:
    if isinstance(raw, bool) or not isinstance(raw, int | float) or not math.isfinite(raw):
        return None
    return float(raw)


def _station(ref: str, item: Any) -> dict[str, Any] | None:
    details = item.get("details") if isinstance(item, dict) else None
    if not isinstance(details, dict):
        return None
    lat, lon = _number(details.get("lat")), _number(details.get("lon"))
    if lat is None or lon is None:
        return None
    return {
        "id": ref,
        "name": str(details.get("name") or ref).strip(),
        "lat": lat,
        "lon": lon,
        "river": str(details.get("water-body-name") or "").strip(),
        # None of it is read through the service
        "sensors": [],
    }


def parse_stations(document: Any) -> list[dict[str, Any]]:
    """The stations that have a position."""
    locations = document.get("payload") if isinstance(document, dict) else None
    found = (_station(str(ref), item) for ref, item in (locations or {}).items())
    return [station for station in found if station is not None]


def _readings(items: list[Any], parameter: str) -> dict[str, Reading]:
    """The newest value of one parameter, by station."""
    _, divided_by = MEASURES[parameter]
    found = {}
    for item in items:
        if not isinstance(item, dict) or item.get("par") != parameter or not item.get("loc"):
            continue
        value, seconds = _number(item.get("val")), _number(item.get("timestamp"))
        if value is not None and seconds is not None:
            when = datetime.fromtimestamp(seconds, UTC)
            found[str(item["loc"])] = Reading(when, round(value / divided_by, DECIMALS))
    return found


def parse_latest(document: Any) -> dict[str, dict[str, Reading]]:
    """The newest reading of each sensor, by station."""
    items = document.get("payload") if isinstance(document, dict) else None
    latest: dict[str, dict[str, Reading]] = {}
    for parameter, (key, _) in MEASURES.items():
        for station, reading in _readings(items or [], parameter).items():
            latest.setdefault(station, {}).setdefault(key, reading)
    return latest


class Existenz:
    """What Existenz has of every Swiss station, asked for once for all of a home's."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._session = async_get_clientsession(hass)
        self._latest: dict[str, dict[str, Reading]] = {}
        self._read: datetime | None = None
        self._turn = asyncio.Lock()

    async def stations(self) -> list[dict[str, Any]]:
        document = await get_json(self._session, f"{EXISTENZ_URL}/locations", PARAMS)
        return parse_stations(document)

    async def newest(self, station: str) -> dict[str, Reading]:
        async with self._turn:
            now = dt_util.utcnow()
            if self._read is None or now - self._read >= KEPT_FOR:
                document = await get_json(self._session, f"{EXISTENZ_URL}/latest", PARAMS)
                self._latest, self._read = parse_latest(document), now
        return self._latest.get(station, {})
