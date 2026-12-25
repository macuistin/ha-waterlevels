"""Client for the Finnish Environment Institute's (SYKE) hydrology interface (Finland).

Everything that talks to SYKE or parses its OData JSON lives here, so it can be tested
without Home Assistant. The parse_* functions are pure. SYKE publishes the data under CC BY 4.0.
A SYKE place measures one quantity, so a station here is a place that measures a level
(in centimetres) or a discharge (in cubic metres per second), with one value a day.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import math
import re
from typing import Any

import aiohttp
from aiohttp import hdrs

from ...api import Reading, StationNotFound, WaterlevelError, parse_time
from ...const import JSON_MEDIA_TYPE, SYKE_URL
from ...country import get_json

# SYKE's quantity ids for a place, and the table each one's daily values are in
LEVEL_QUANTITY = 1
DISCHARGE_QUANTITY = 2
TABLES = {LEVEL_QUANTITY: "Vedenkorkeus", DISCHARGE_QUANTITY: "Virtaama"}
# To metres for a level and to m³/s for a discharge
FACTORS = {LEVEL_QUANTITY: 0.01, DISCHARGE_QUANTITY: 1.0}
# The data-quality flag "possibly erroneous value"
SUSPECT_FLAG = 4
# Each update reads this many days, which covers a few missing days
RECENT_DAYS = 10
# A station whose newest reading is older than this is treated as not reporting
SILENT_AFTER_DAYS = 14
HEADERS: dict[str, str] = {hdrs.ACCEPT: JSON_MEDIA_TYPE}
COORDINATE = re.compile(r"^(\d{2})(\d{2})(\d{2})$")
# A server page holds 500 places; follow the links to the rest, but never forever
MAX_PAGES = 20


def _number(raw: object) -> float | None:
    if isinstance(raw, bool) or not isinstance(raw, int | float | str):
        return None
    try:
        value = float(raw)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _degrees(raw: object) -> float | None:
    """Degrees from SYKE's "DDMMSS" text, such as "622536" for 62 degrees 25 minutes 36 seconds."""
    match = COORDINATE.match(str(raw or ""))
    if match is None:
        return None
    degrees, minutes, seconds = (int(part) for part in match.groups())
    if minutes >= 60 or seconds >= 60:
        return None
    return round(degrees + minutes / 60 + seconds / 3600, 6)


def parse_stations(items: object) -> list[dict[str, Any]]:
    """Parse place records into stations. A place with no position is left out.

    A discharge place has "(discharge)" after its name, as a level place on the same
    river can have the same name.
    """
    found: list[dict[str, Any]] = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict) or item.get("Suure_Id") not in TABLES:
            continue
        lat, lon = _degrees(item.get("KoordLat")), _degrees(item.get("KoordLong"))
        if lat is None or lon is None or not isinstance(item.get("Paikka_Id"), int):
            continue
        quantity = item["Suure_Id"]
        name = str(item.get("Nimi") or item["Paikka_Id"]).strip().rstrip(",")
        found.append(
            {
                "station": str(item["Paikka_Id"]),
                "quantity": quantity,
                "name": name if quantity == LEVEL_QUANTITY else f"{name} (discharge)",
                "river": str(item.get("PaaVesalNimi") or "").strip(),
                "municipality": str(item.get("KuntaNimi") or "").strip(),
                "latitude": lat,
                "longitude": lon,
            }
        )
    return found


def parse_readings(payload: object, quantity: int) -> list[Reading]:
    """Parse a place's daily values into readings in m or m³/s, oldest first.

    Values SYKE flags as possibly erroneous are left out.
    """
    items = payload.get("value") if isinstance(payload, dict) else None
    readings = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict) or item.get("Lippu_id") == SUSPECT_FLAG:
            continue
        value, time = _number(item.get("Arvo")), parse_time(str(item.get("Aika", "")))
        if value is not None and time is not None:
            readings.append(Reading(time, round(value * FACTORS[quantity], 4)))
    return sorted(readings, key=lambda r: r.time)


class SykeApi:
    """Async access to SYKE's hydrology data."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def stations(self) -> list[dict[str, Any]]:
        """Every place in continuous use that measures a level or a discharge."""
        params: dict[str, str | int] = {
            "$filter": "(Suure_Id eq 1 or Suure_Id eq 2) and Tila_Id eq 1",
            "$select": "Paikka_Id,Suure_Id,Nimi,KoordLat,KoordLong,PaaVesalNimi,KuntaNimi",
        }
        places: list[Any] = []
        url: str | None = f"{SYKE_URL}/Paikka"
        for _ in range(MAX_PAGES):
            if url is None:
                break
            page = await self._page(url, params)
            places.extend(page.get("value") or [])
            # The next page's link has the query in it already
            url = page.get("odata.nextLink")
            params = {}
        return parse_stations(places)

    async def _page(self, url: str, params: dict[str, str | int]) -> dict[str, Any]:
        payload = await get_json(self._session, url, params, HEADERS)
        if not isinstance(payload, dict):
            raise WaterlevelError(f"Unexpected answer from {url}")
        return payload

    async def readings(self, station: str, quantity: int, now: datetime) -> list[Reading]:
        """A station's daily values of the last few days."""
        since = (now - timedelta(days=RECENT_DAYS)).strftime("%Y-%m-%dT00:00:00")
        params: dict[str, str | int] = {
            "$filter": f"Paikka_Id eq {int(station)} and Aika ge datetime'{since}'",
            "$orderby": "Aika",
        }
        payload = await get_json(self._session, f"{SYKE_URL}/{TABLES[quantity]}", params, HEADERS)
        return parse_readings(payload, quantity)

    async def check(self, station: str, quantity: int, now: datetime) -> None:
        """Raise StationNotFound unless the station has a value in the last two weeks."""
        since = now - timedelta(days=SILENT_AFTER_DAYS)
        readings = await self.readings(station, quantity, now)
        if not readings or readings[-1].time < since:
            raise StationNotFound(f"No recent readings for station {station}")
