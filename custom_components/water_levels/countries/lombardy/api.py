"""Client for Lombardy's river data from ARPA Lombardia, on the region's open data portal.

The portal (dati.lombardia.it) is a Socrata service that needs no key. One dataset lists the
sensors and another holds their ten-minute values for the current month. A station is a
level sensor and, at about a third of them, a discharge sensor. Everything that talks to the
portal or parses its JSON lives here, so it can be tested without Home Assistant. The parse_*
functions are pure.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import math
from typing import Any

import aiohttp
from homeassistant.util import dt as dt_util

from ...api import Reading, StationNotFound
from ...const import ARPAL_SENSORS_URL, ARPAL_VALUES_URL, WATER_LEVEL
from ...country import get_json

# What the dataset calls each quantity, the sensor it fills, and what turns its unit into ours:
# levels are centimetres on the gauge's own zero
QUANTITIES = {
    "Livello Idrometrico": (WATER_LEVEL, 0.01),
    "Portata fiume": ("discharge", 1.0),
}
# The same by sensor key
QUANTITIES_BY_KEY = {key: (key, factor) for key, factor in QUANTITIES.values()}
# A station whose newest reading is older than this is treated as not reporting
SILENT_AFTER_DAYS = 7
# How far back the shared request reads, for the newest value and the trend
WINDOW = timedelta(hours=6)
# Times are "ora solare" (Central European Time without daylight saving) all year
CET = timedelta(hours=1)
# Socrata answers at most 50,000 rows a request
LIMIT = 50_000


def _number(raw: object) -> float | None:
    try:
        value = float(str(raw).strip())
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _time(raw: object) -> datetime | None:
    try:
        return datetime.fromisoformat(str(raw)).replace(tzinfo=UTC) - CET
    except ValueError:
        return None


def _stamp(moment: datetime) -> str:
    """A time as the dataset writes it, in its own CET."""
    return (moment + CET).strftime("%Y-%m-%dT%H:%M:%S")


def parse_stations(payload: object) -> list[dict[str, Any]]:
    """Parse the sensor list into stations, each with its level and discharge sensor ids.

    A sensor that is no longer in service ("storico"), one for another quantity, and a station
    without a position or a level or discharge sensor are left out.
    """
    stations: dict[str, dict[str, Any]] = {}
    for item in payload if isinstance(payload, list) else []:
        if not isinstance(item, dict) or item.get("storico") != "N":
            continue
        quantity = QUANTITIES.get(str(item.get("tipologia")))
        lat, lon = _number(item.get("lat")), _number(item.get("lng"))
        if quantity is None or lat is None or lon is None or not item.get("idstazione"):
            continue
        station = stations.setdefault(
            str(item["idstazione"]),
            {
                "station": str(item["idstazione"]),
                "name": str(item.get("nomestazione") or item["idstazione"]).strip(),
                "province": str(item.get("provincia") or "").strip(),
                "elevation": _number(item.get("quota")),
                "latitude": lat,
                "longitude": lon,
                "series": {},
            },
        )
        station["series"][quantity[0]] = str(item["idsensore"])
    return list(stations.values())


def parse_values(
    payload: object, sensors: dict[str, tuple[str, float]]
) -> dict[str, list[Reading]]:
    """Parse the values into {sensor id: readings, oldest first}.

    `sensors` maps a sensor id to its sensor key and unit factor. A value the portal marks as
    not valid is left out.
    """
    found: dict[str, list[Reading]] = {}
    for item in payload if isinstance(payload, list) else []:
        if not isinstance(item, dict) or item.get("stato") != "VA":
            continue
        _, factor = sensors.get(str(item.get("idsensore")), ("", 0.0))
        value, moment = _number(item.get("valore")), _time(item.get("data"))
        if not factor or value is None or moment is None:
            continue
        found.setdefault(str(item["idsensore"]), []).append(
            Reading(moment, round(value * factor, 4))
        )
    return {sensor: sorted(readings, key=lambda r: r.time) for sensor, readings in found.items()}


def _in_list(ids: list[str]) -> str:
    return ",".join(f"'{sensor}'" for sensor in ids)


class ArpalApi:
    """Async access to Lombardy's river levels and discharges."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session
        self._factors: dict[str, tuple[str, float]] = {}

    async def stations(self) -> list[dict[str, Any]]:
        """Every station in service with a level or discharge sensor."""
        params: dict[str, str | int] = {
            "$where": (
                "storico='N' AND (tipologia='Livello Idrometrico' OR tipologia='Portata fiume')"
            ),
            "$limit": 5000,
        }
        found = parse_stations(await get_json(self._session, ARPAL_SENSORS_URL, params))
        self._factors = {
            sensor: QUANTITIES_BY_KEY[key]
            for station in found
            for key, sensor in station["series"].items()
        }
        return found

    async def latest(self) -> dict[str, list[Reading]]:
        """The last few hours of every sensor's readings, in one request."""
        if not self._factors:
            await self.stations()
        since = dt_util.utcnow() - WINDOW
        params: dict[str, str | int] = {
            "$where": f"idsensore in({_in_list(list(self._factors))}) AND data > '{_stamp(since)}'",
            "$order": "data",
            "$limit": LIMIT,
        }
        return parse_values(await get_json(self._session, ARPAL_VALUES_URL, params), self._factors)

    async def check(self, station: dict[str, Any], now: datetime) -> list[str]:
        """The station's sensors that have reported lately.

        Raises StationNotFound when neither its level nor its discharge has.
        """
        ids = list(station["series"].values())
        params: dict[str, str | int] = {
            "$select": "idsensore,max(data) as last",
            "$where": f"idsensore in({_in_list(ids)}) AND stato='VA' "
            f"AND data > '{_stamp(now - timedelta(days=SILENT_AFTER_DAYS))}'",
            "$group": "idsensore",
        }
        rows = await get_json(self._session, ARPAL_VALUES_URL, params)
        seen = {str(r.get("idsensore")) for r in rows if isinstance(r, dict)}
        sensors = [key for key, sensor in station["series"].items() if sensor in seen]
        if not sensors:
            raise StationNotFound(f"No recent readings for station {station['station']}")
        return sensors
