"""Client for the Czech Hydrometeorological Institute's (CHMI) open hydrology data (Czechia).

Everything that talks to CHMI or parses its JSON lives here, so it can be tested without
Home Assistant. The parse_* functions are pure. CHMI asks that its data is credited to it,
is not changed in meaning, and is not downloaded excessively.
"""

from __future__ import annotations

from datetime import datetime
import math
from typing import Any

import aiohttp

from ...api import Reading, StationNotFound, parse_time
from ...const import CHMI_URL
from ...country import get_json

LEVEL = "H"
FLOW = "Q"
WATER_TEMPERATURE = "TH"
# CHMI's units, and what turns each into metres, cubic metres per second or degrees Celsius
UNITS = {LEVEL: ("CM", 0.01), FLOW: ("M3_S", 1.0), WATER_TEMPERATURE: ("0C", 1.0)}
OBJECT_PREFIX = "0-203-1-"
# The flood activity degrees, 1 to 3, as columns of the metadata
DEGREE_COLUMNS = {"spa1": "SPA1H", "spa2": "SPA2H", "spa3": "SPA3H"}
# A station whose newest reading is older than this is treated as not reporting
SILENT_AFTER_DAYS = 7


def _number(raw: object) -> float | None:
    if isinstance(raw, bool) or not isinstance(raw, int | float) or not math.isfinite(raw):
        return None
    return float(raw)


def parse_stations(payload: object) -> list[dict[str, Any]]:
    """Parse the station metadata, with each station's three flood degrees in metres.

    A station without all three degrees has no levels.
    """
    data = payload.get("data") if isinstance(payload, dict) else None
    table = data.get("data") if isinstance(data, dict) else None
    header = table.get("header") if isinstance(table, dict) else None
    rows = table.get("values") if isinstance(table, dict) else None
    if not isinstance(header, str) or not isinstance(rows, list):
        return []
    columns = {name: i for i, name in enumerate(header.split(","))}
    needed = ("objID", "DBC", "STATION_NAME", "STREAM_NAME", "GEOGR1", "GEOGR2")
    if not all(name in columns for name in needed):
        return []
    stations: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, list) or len(row) < len(columns):
            continue
        lat, lon = _number(row[columns["GEOGR1"]]), _number(row[columns["GEOGR2"]])
        if lat is None or lon is None or not row[columns["DBC"]]:
            continue
        degrees = {
            key: _number(row[columns[column]]) if column in columns else None
            for key, column in DEGREE_COLUMNS.items()
        }
        levels = (
            {key: round(value / 100, 3) for key, value in degrees.items() if value is not None}
            if all(value is not None for value in degrees.values())
            else {}
        )
        stations.append(
            {
                "station": str(row[columns["DBC"]]),
                "object_id": str(row[columns["objID"]]),
                "name": str(row[columns["STATION_NAME"]] or row[columns["DBC"]]).strip(),
                "river": str(row[columns["STREAM_NAME"]] or ""),
                "latitude": lat,
                "longitude": lon,
                "levels": levels,
            }
        )
    return stations


def parse_data(payload: object) -> dict[str, list[Reading]]:
    """Parse a station's file into {"H": levels in m, "Q": flows in m³/s, "TH": °C}.

    Each is oldest first, and a station has only the series it measures. The forecast
    series in the file are ignored.
    """
    objects = payload.get("objList") if isinstance(payload, dict) else None
    series = objects[0].get("tsList") if isinstance(objects, list) and objects else None
    found: dict[str, list[Reading]] = {}
    for item in series if isinstance(series, list) else []:
        if not isinstance(item, dict) or item.get("tsConID") not in UNITS:
            continue
        unit, factor = UNITS[item["tsConID"]]
        if item.get("unit") != unit:
            continue
        readings = []
        for point in item.get("tsData") or []:
            value = _number(point.get("value")) if isinstance(point, dict) else None
            time = parse_time(str(point.get("dt", ""))) if isinstance(point, dict) else None
            if value is not None and time is not None:
                readings.append(Reading(time, round(value * factor, 4)))
        if readings:
            found[item["tsConID"]] = sorted(readings, key=lambda r: r.time)
    return found


class ChmiApi:
    """Async access to CHMI's open hydrology data."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def stations(self) -> list[dict[str, Any]]:
        """Every station in the metadata file."""
        return parse_stations(await get_json(self._session, f"{CHMI_URL}/metadata/meta1.json"))

    async def readings(self, object_id: str) -> dict[str, list[Reading]]:
        """A station's level and flow readings so far today (and recent days)."""
        return parse_data(await get_json(self._session, f"{CHMI_URL}/data/{object_id}.json"))

    async def sensors(self, object_id: str, now: datetime) -> list[str]:
        """Which sensors a station has: "0001" (level), "discharge" and "water_temperature".

        Raises StationNotFound when it has no recent reading of a level or flow.
        """
        latest = await self.readings(object_id)
        recent_after = now.timestamp() - SILENT_AFTER_DAYS * 86400
        live = {
            k for k, readings in latest.items() if readings[-1].time.timestamp() >= recent_after
        }
        if not live & {LEVEL, FLOW}:
            raise StationNotFound(f"No recent readings for station {object_id}")
        return (
            (["0001"] if LEVEL in live else [])
            + (["discharge"] if FLOW in live else [])
            + (["water_temperature"] if WATER_TEMPERATURE in live else [])
        )
