"""Client for Danish river and lake data from Danmarks Miljøportal's VanDa hydrometry API.

Everything that talks to vandah.miljoeportal.dk or parses its JSON lives here, so it can be
tested without Home Assistant. The parse_* functions are pure. The reading endpoints need
no key. Stations are placed in ETRS89 / UTM zone 32N (EPSG:25832), which `utm32_to_wgs84`
turns into latitude and longitude. Levels come in centimetres and flows in litres a second.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import math
from typing import Any

import aiohttp

from ...api import Reading, StationNotFound, parse_time
from ...const import VANDAH_URL
from ...country import get_json

# Examination types for a level and a flow reading, and the places that measure them
LEVEL_TYPE = 25
FLOW_TYPE = 27
# The datalogger's battery voltage, in volts. It is read from the general measurements endpoint,
# which needs the examination type asked for
BATTERY_TYPE = 42
LOCATION_TYPES = {"Vandløb", "Sø", "Hav", "Havn"}
# A station with no reading newer than this is left out of the list and can't be added
SILENT_AFTER_DAYS = 7
# How much of a station's recent record is read to find its newest value and its trend
READ_WINDOW = timedelta(hours=6)
# What each sensor is read from, and the factor that turns its unit into ours
ENDPOINTS = {
    "0001": ("water-levels", LEVEL_TYPE, 0.01),
    "discharge": ("water-flows", FLOW_TYPE, 0.001),
    "0003": ("measurements/results/all", BATTERY_TYPE, 1.0),
}
# A station has to report one of these to be listed; its battery alone doesn't make it a gauge
GAUGE_SENSORS = {"0001", "discharge"}

# GRS80 ellipsoid and UTM zone 32N
_A = 6378137.0
_F = 1 / 298.257222101
_K0 = 0.9996
_E0 = 500000.0
_LON0 = math.radians(9.0)


def utm32_to_wgs84(easting: float, northing: float) -> tuple[float, float]:
    """Latitude and longitude from ETRS89 / UTM zone 32N (Krüger series, to well under a metre)."""
    n = _F / (2 - _F)
    big_a = _A / (1 + n) * (1 + n**2 / 4 + n**4 / 64)
    beta = (
        n / 2 - 2 * n**2 / 3 + 37 * n**3 / 96,
        n**2 / 48 + n**3 / 15,
        17 * n**3 / 480,
    )
    delta = (
        2 * n - 2 * n**2 / 3 - 2 * n**3,
        7 * n**2 / 3 - 8 * n**3 / 5,
        56 * n**3 / 15,
    )
    xi = northing / (_K0 * big_a)
    eta = (easting - _E0) / (_K0 * big_a)
    xi_p = xi - sum(
        b * math.sin(2 * j * xi) * math.cosh(2 * j * eta) for j, b in enumerate(beta, 1)
    )
    eta_p = eta - sum(
        b * math.cos(2 * j * xi) * math.sinh(2 * j * eta) for j, b in enumerate(beta, 1)
    )
    chi = math.asin(math.sin(xi_p) / math.cosh(eta_p))
    lat = chi + sum(d * math.sin(2 * j * chi) for j, d in enumerate(delta, 1))
    lon = _LON0 + math.atan2(math.sinh(eta_p), math.cos(xi_p))
    return math.degrees(lat), math.degrees(lon)


def _number(raw: object) -> float | None:
    if isinstance(raw, bool) or not isinstance(raw, int | float) or not math.isfinite(raw):
        return None
    return float(raw)


def parse_stations(payload: object, now: datetime) -> list[dict[str, Any]]:
    """Parse the station list into the places that report a recent level or flow.

    A place can have several measurement points. The first with a recent level or flow is
    used. A station without a UTM 32N position is left out.
    """
    cutoff = (now - timedelta(days=SILENT_AFTER_DAYS)).isoformat()
    found: list[dict[str, Any]] = []
    for item in payload if isinstance(payload, list) else []:
        if not isinstance(item, dict) or item.get("locationType") not in LOCATION_TYPES:
            continue
        place = item.get("location")
        if not isinstance(place, dict) or str(place.get("srid")) != "25832":
            continue
        easting, northing = _number(place.get("x")), _number(place.get("y"))
        if easting is None or northing is None or not item.get("stationId"):
            continue
        chosen = _first_reporting_point(item.get("measurementPoints"), cutoff)
        if chosen is None:
            continue
        lat, lon = utm32_to_wgs84(easting, northing)
        name = str(item.get("name") or item["stationId"]).strip()
        found.append(
            {
                "station": str(item["stationId"]),
                "name": name,
                "river": name.split(",")[0].strip() if item["locationType"] == "Vandløb" else "",
                "latitude": round(lat, 6),
                "longitude": round(lon, 6),
                "point": chosen[0],
                "sensors": chosen[1],
            }
        )
    return found


def _first_reporting_point(points: object, cutoff: str) -> tuple[int, list[str]] | None:
    """The first measurement point with a recent level or flow, and the sensors it has."""
    for point in points if isinstance(points, list) else []:
        if not isinstance(point, dict) or not isinstance(point.get("number"), int):
            continue
        types = {
            e.get("examinationTypeSc")
            for e in point.get("examinations") or []
            if isinstance(e, dict) and str(e.get("latestResult") or "") > cutoff
        }
        sensors = [key for key, (_, kind, _) in ENDPOINTS.items() if kind in types]
        if GAUGE_SENSORS & set(sensors):
            return point["number"], sensors
    return None


def parse_results(payload: object, point: int, kind: int, factor: float) -> list[Reading]:
    """Parse a reading endpoint's answer into one measurement point's readings, oldest first."""
    found: dict[datetime, float] = {}
    for station in payload if isinstance(payload, list) else []:
        for item in station.get("results") or [] if isinstance(station, dict) else []:
            if (
                not isinstance(item, dict)
                or item.get("measurementPointNumber") != point
                or item.get("examinationTypeSc") != kind
                or (value := _number(item.get("result"))) is None
                or (time := parse_time(str(item.get("measurementDateTime", "")))) is None
            ):
                continue
            found[time] = round(value * factor, 4)
    return [Reading(time, value) for time, value in sorted(found.items())]


def _window(now: datetime, span: timedelta) -> dict[str, str | int]:
    """The from and to the service asks for together, in UTC."""
    return {
        "from": (now - span).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "to": (now + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


class VandahApi:
    """Async access to Danmarks Miljøportal's hydrometry readings."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def stations(self, now: datetime) -> list[dict[str, Any]]:
        """Every station with a recent level or flow."""
        params: dict[str, str | int] = {
            "withResultsAfter": (now - timedelta(days=SILENT_AFTER_DAYS)).strftime("%Y-%m-%d")
        }
        payload = await get_json(self._session, f"{VANDAH_URL}/stations", params)
        return parse_stations(payload, now)

    async def readings(
        self, place: tuple[str, int], sensor: str, now: datetime, span: timedelta = READ_WINDOW
    ) -> list[Reading]:
        """A station's readings of one sensor over the last `span`, oldest first.

        `place` is the station's id and the number of its measurement point.
        """
        station, point = place
        endpoint, kind, factor = ENDPOINTS[sensor]
        params: dict[str, str | int] = {"stationId": station, **_window(now, span)}
        if endpoint.startswith("measurements/"):
            params["examinationTypeSc"] = kind
        payload = await get_json(self._session, f"{VANDAH_URL}/{endpoint}", params)
        return parse_results(payload, point, kind, factor)

    async def sensors(self, place: tuple[str, int], wanted: list[str], now: datetime) -> list[str]:
        """Which of `wanted` have a recent reading. Raises StationNotFound when none has."""
        found = [
            sensor
            for sensor in wanted
            if await self.readings(place, sensor, now, timedelta(days=SILENT_AFTER_DAYS))
        ]
        if not found:
            raise StationNotFound(f"No recent readings for station {place[0]}")
        return found
