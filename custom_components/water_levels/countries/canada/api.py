"""Client for Environment and Climate Change Canada's hydrometric API (Canada).

Everything that talks to ECCC or parses its GeoJSON lives here, so it can be tested without
Home Assistant. The parse_* functions are pure. The data is published under the ECCC Data
Services End-use Licence, which asks for the attribution "Data Source: Environment and
Climate Change Canada".
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import aiohttp

from ...api import Reading, StationNotFound, WaterlevelError, parse_time
from ...const import ECCC_DAILY_URL, ECCC_REALTIME_URL, ECCC_STATIONS_URL

TIMEOUT = aiohttp.ClientTimeout(total=30)
# The most features one request may return
MAX_FEATURES = 10000
# Values of a station's REAL_TIME property that mean it publishes no live data
NOT_REAL_TIME = (0, "0", False, "N", "No", "no", "false")


def _number(raw: object) -> float | None:
    """A JSON number as a float, or None for anything else (a bool is not a reading)."""
    if isinstance(raw, bool) or not isinstance(raw, int | float):
        return None
    return float(raw)


def _features(payload: object) -> list[dict[str, Any]]:
    """The properties of every feature in a GeoJSON collection, with its geometry as "geometry"."""
    items = payload.get("features") if isinstance(payload, dict) else None
    rows: list[dict[str, Any]] = []
    for item in items if isinstance(items, list) else []:
        if isinstance(item, dict) and isinstance(item.get("properties"), dict):
            rows.append({**item["properties"], "geometry": item.get("geometry")})
    return rows


def parse_stations(payload: object) -> list[dict[str, Any]]:
    """Parse a station list into dicts with a number, name, location and province.

    Stations with no coordinates, and stations that publish no real-time data, are left out.
    """
    stations: list[dict[str, Any]] = []
    for row in _features(payload):
        ref = str(row.get("STATION_NUMBER") or "").strip()
        geometry = row.get("geometry")
        coords = geometry.get("coordinates") if isinstance(geometry, dict) else None
        if not ref or not isinstance(coords, list) or len(coords) < 2:
            continue
        lon, lat = _number(coords[0]), _number(coords[1])
        if lon is None or lat is None or row.get("REAL_TIME") in NOT_REAL_TIME:
            continue
        # ECCC writes names in capitals ("BOW RIVER AT CALGARY")
        name = str(row.get("STATION_NAME") or "").strip().title() or f"Station {ref}"
        stations.append(
            {
                "station": ref,
                "name": name,
                "latitude": lat,
                "longitude": lon,
                # The province or territory fills the river slot in the station list
                "river": str(row.get("PROV_TERR_STATE_LOC") or "").strip(),
            }
        )
    return stations


def parse_readings(payload: object) -> dict[str, list[Reading]]:
    """Parse real-time readings into {"level": [...], "discharge": [...]}, oldest first.

    A reading may have a level, a discharge or both, so each series skips the rows without
    its value.
    """
    series: dict[str, list[Reading]] = {"level": [], "discharge": []}
    for row in _features(payload):
        time = parse_time(str(row.get("DATETIME") or ""))
        if time is None:
            continue
        for key, field in (("level", "LEVEL"), ("discharge", "DISCHARGE")):
            if (value := _number(row.get(field))) is not None:
                series[key].append(Reading(time, value))
    for readings in series.values():
        readings.sort(key=lambda reading: reading.time)
    return series


def parse_daily_means(payload: object) -> list[Reading]:
    """Parse daily mean levels into readings, oldest first."""
    readings: list[Reading] = []
    for row in _features(payload):
        time = parse_time(str(row.get("DATE") or ""))
        value = _number(row.get("LEVEL"))
        if time is not None and value is not None:
            readings.append(Reading(time, value))
    return sorted(readings, key=lambda reading: reading.time)


class EcccApi:
    """Async access to ECCC's hydrometric API, without an account."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def _get_json(self, url: str, params: dict[str, str | int]) -> Any:
        try:
            async with self._session.get(
                url, params={"f": "json", **params}, timeout=TIMEOUT
            ) as response:
                response.raise_for_status()
                return await response.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise WaterlevelError(f"Error fetching {url} from ECCC: {err}") from err

    async def stations_in(
        self, west: float, south: float, east: float, north: float
    ) -> list[dict[str, Any]]:
        """Stations inside a bounding box that publish real-time data."""
        params: dict[str, str | int] = {
            "bbox": f"{west:.5f},{south:.5f},{east:.5f},{north:.5f}",
            "limit": 1000,
        }
        return parse_stations(await self._get_json(ECCC_STATIONS_URL, params))

    async def readings_since(self, station: str, since: datetime) -> dict[str, list[Reading]]:
        """A station's real-time readings from a time onward, as level and discharge series."""
        params: dict[str, str | int] = {
            "STATION_NUMBER": station,
            "datetime": f"{since.strftime('%Y-%m-%dT%H:%M:%SZ')}/..",
            "sortby": "DATETIME",
            "limit": 1000,
        }
        return parse_readings(await self._get_json(ECCC_REALTIME_URL, params))

    async def probe(self, station: str, since: datetime) -> dict[str, list[Reading]]:
        """A station's recent readings. Raises StationNotFound when it has no level reading."""
        readings = await self.readings_since(station, since)
        if not readings["level"]:
            raise StationNotFound(f"No recent level readings for ECCC station {station}")
        return readings

    async def daily_means(self, station: str) -> list[Reading]:
        """A station's daily mean levels, newest 10,000 days at most, oldest first."""
        params: dict[str, str | int] = {
            "STATION_NUMBER": station,
            "sortby": "-DATE",
            "limit": MAX_FEATURES,
        }
        return parse_daily_means(await self._get_json(ECCC_DAILY_URL, params))
