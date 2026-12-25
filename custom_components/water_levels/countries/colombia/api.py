"""Client for Colombian river levels from IDEAM, on the national open data portal.

IDEAM's raw hourly river levels are a Socrata dataset on datos.gov.co that needs no key. The
portal is filled in a daily batch, so its newest value is a day or two old. Everything that
talks to the portal or parses its JSON lives here, so it can be tested without Home Assistant.
The parse_* functions are pure.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import math
import re
from typing import Any

import aiohttp
from homeassistant.util import dt as dt_util

from ...api import Reading, StationNotFound
from ...const import IDEAM_URL
from ...country import get_json

# A station that has not reported for this long is treated as not reporting
SILENT_AFTER_DAYS = 7
# How far back a station's readings are read, for the newest value and the trend
WINDOW = timedelta(days=3)
# Colombia keeps UTC-5 all year. The dataset doesn't say, so its times are read as local time.
COLOMBIA = timedelta(hours=5)
# The units the dataset writes for metres
METRES = {"m", "mt"}
# A level below this is a sensor fault, not a river
FAULT = -50.0
STATION_FIELDS = (
    "codigoestacion,nombreestacion,latitud,longitud,departamento,municipio,zonahidrografica"
)


def _number(raw: object) -> float | None:
    try:
        value = float(str(raw).strip())
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _time(raw: object) -> datetime | None:
    try:
        return datetime.fromisoformat(str(raw)).replace(tzinfo=UTC) + COLOMBIA
    except ValueError:
        return None


def _stamp(moment: datetime) -> str:
    """A time as the dataset writes it, in local time."""
    return (moment - COLOMBIA).strftime("%Y-%m-%dT%H:%M:%S")


def station_name(raw: object) -> str:
    """The name without the code IDEAM appends in brackets, in title case."""
    return re.sub(r"\s*\[[^\]]*\]\s*$", "", str(raw or "")).strip().title()


def parse_stations(payload: object) -> list[dict[str, Any]]:
    """Parse the stations that reported lately. One without a position is left out."""
    found: dict[str, dict[str, Any]] = {}
    for item in payload if isinstance(payload, list) else []:
        if not isinstance(item, dict) or not item.get("codigoestacion"):
            continue
        lat, lon = _number(item.get("latitud")), _number(item.get("longitud"))
        if lat is None or lon is None:
            continue
        code = str(item["codigoestacion"])
        found.setdefault(
            code,
            {
                "station": code,
                "name": station_name(item.get("nombreestacion")) or code,
                "latitude": lat,
                "longitude": lon,
                "department": str(item.get("departamento") or "").strip(),
                "municipality": str(item.get("municipio") or "").strip(),
                "zone": str(item.get("zonahidrografica") or "").strip(),
                "last": _time(item.get("last")),
            },
        )
    return list(found.values())


def parse_levels(payload: object) -> list[Reading]:
    """Parse a station's levels into readings in metres, oldest first.

    A value that isn't a number, a fault, or in another unit is left out.
    """
    readings = []
    for item in payload if isinstance(payload, list) else []:
        if not isinstance(item, dict) or str(item.get("unidadmedida", "")).lower() not in METRES:
            continue
        value, moment = _number(item.get("valorobservado")), _time(item.get("fechaobservacion"))
        if value is not None and value > FAULT and moment is not None:
            readings.append(Reading(moment, value))
    return sorted(readings, key=lambda r: r.time)


class IdeamApi:
    """Async access to Colombia's river levels."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def stations(self) -> list[dict[str, Any]]:
        """The stations that reported a level in the last week."""
        since = dt_util.utcnow() - timedelta(days=SILENT_AFTER_DAYS)
        params: dict[str, str | int] = {
            "$select": f"{STATION_FIELDS},max(fechaobservacion) as last",
            "$where": f"fechaobservacion > '{_stamp(since)}'",
            "$group": STATION_FIELDS,
            "$limit": 5000,
        }
        return parse_stations(await get_json(self._session, IDEAM_URL, params))

    async def levels(self, station: str) -> list[Reading]:
        """A station's levels of the last few days."""
        params: dict[str, str | int] = {
            "$where": (
                f"codigoestacion='{station}' "
                f"AND fechaobservacion > '{_stamp(dt_util.utcnow() - WINDOW)}'"
            ),
            "$order": "fechaobservacion DESC",
            "$limit": 500,
        }
        return parse_levels(await get_json(self._session, IDEAM_URL, params))

    async def check(self, station: str, now: datetime) -> None:
        """Raise StationNotFound unless the station reported a level in the last week."""
        params: dict[str, str | int] = {
            "$where": (
                f"codigoestacion='{station}' "
                f"AND fechaobservacion > '{_stamp(now - timedelta(days=SILENT_AFTER_DAYS))}'"
            ),
            "$order": "fechaobservacion DESC",
            "$limit": 5,
        }
        if not parse_levels(await get_json(self._session, IDEAM_URL, params)):
            raise StationNotFound(f"No recent readings for station {station}")
