"""Client for PEGELONLINE, the German federal waterways authority's river gauge API.

Everything that talks to PEGELONLINE or parses its JSON lives here, so it can be tested
without Home Assistant. The parse_* functions are pure. The data is published under the
Data licence Germany, Zero, version 2.0, which asks for no attribution.

PEGELONLINE reports water levels in centimetres above the gauge's zero. Everything this
module returns is in metres, as every other source's levels are.
"""

from __future__ import annotations

from datetime import UTC
from http import HTTPStatus
from typing import Any

import aiohttp

from ...api import Reading, StationNotFound, WaterlevelError, parse_time
from ...const import (
    PEGELONLINE_MEASUREMENTS_URL,
    PEGELONLINE_STATION_URL,
    PEGELONLINE_STATIONS_URL,
)

TIMEOUT = aiohttp.ClientTimeout(total=30)
LEVEL_SERIES = "W"
FLOW_SERIES = "Q"
# Extra measurements a gauge may have, by PEGELONLINE's short name: the sensor key, the unit
# the series must have (None for pH, which has none), and the factor to the sensor's unit.
# Only these are read; a series in another unit is left out rather than shown wrongly.
EXTRA_SERIES: dict[str, tuple[str, str | None, float]] = {
    "WT": ("water_temperature", "°C", 1.0),
    "LT": ("air_temperature", "°C", 1.0),
    "O2": ("oxygen", "mg/l", 1.0),
    "PH": ("ph", None, 1.0),
    "VA": ("water_speed", "m/s", 1.0),
    "DFH": ("clearance_height", "cm", 0.01),
    "LF": ("conductivity", "µS/cm", 1.0),
    "TR": ("turbidity", "TE/F", 1.0),
    "WG": ("wind_speed", "m/s", 1.0),
    "WR": ("wind_bearing", "Grad", 1.0),
    "HL": ("humidity", "%", 1.0),
    "SW": ("visibility", "m", 1.0),
    "GRU": ("groundwater_level", "m+NHN", 1.0),
    "V": ("stored_volume", "m³", 1.0),
    "SIGH": ("significant_wave_height", "cm", 0.01),
    "MAXH": ("max_wave_height", "cm", 0.01),
    # Hundredths of a second, as a period in seconds
    "TP": ("wave_period", "1/100s", 0.01),
}
# Other units a series may come in, by short name, with the factor to the sensor's unit
EXTRA_UNIT_FACTORS: dict[str, dict[str, float]] = {
    "LF": {"mS/cm": 1000.0},
    "VA": {"cm/s": 0.01},
    "TR": {"FNU": 1.0},
}
# The gauge marks kept in the config entry, by PEGELONLINE's short name. See thresholds.py.
# MNW (mean low water) is the default Low Water Level.
GAUGE_MARKS = {"MHW": "mhw", "M_I": "m_i", "M_II": "m_ii", "HSW": "hsw", "HHW": "hhw", "MNW": "mnw"}
# Query that makes the station list carry each station's series, and their latest values
_FULL = {
    "includeTimeseries": "true",
    "includeCurrentMeasurement": "true",
    "includeCharacteristicValues": "true",
}


def _number(raw: object) -> float | None:
    """A JSON number as a float, or None for anything else (a bool is not a reading)."""
    if isinstance(raw, bool) or not isinstance(raw, int | float):
        return None
    return float(raw)


def _name(raw: object, default: str) -> str:
    """A station or river name. PEGELONLINE writes them in capitals, so they are title-cased."""
    name = str(raw or "").strip()
    if not name:
        return default
    return name.title() if name.isupper() else name


def _series(item: dict[str, Any], short_name: str) -> dict[str, Any] | None:
    """One of a station's time series by its short name ("W" or "Q"), or None."""
    series = item.get("timeseries")
    for entry in series if isinstance(series, list) else []:
        if isinstance(entry, dict) and entry.get("shortname") == short_name:
            return entry
    return None


def _latest(series: dict[str, Any] | None, factor: float = 1.0) -> Reading | None:
    """The newest reading of a series, scaled by factor, or None if it has none."""
    current = series.get("currentMeasurement") if series else None
    if not isinstance(current, dict):
        return None
    value = _number(current.get("value"))
    time = parse_time(str(current.get("timestamp", "")))
    if value is None or time is None:
        return None
    return Reading(time.astimezone(UTC), round(value * factor, 3))


def _extra_factor(series: dict[str, Any] | None, code: str) -> float | None:
    """The factor from an extra series to its sensor's unit, or None if it can't be read.

    pH has no unit. A series in a unit that is neither the sensor's nor a known alternative
    is left out rather than shown wrongly.
    """
    if series is None:
        return None
    _, unit, factor = EXTRA_SERIES[code]
    if unit is None or series.get("unit") == unit:
        return factor
    return EXTRA_UNIT_FACTORS.get(code, {}).get(str(series.get("unit")))


def parse_gauge_marks(series: dict[str, Any]) -> dict[str, float]:
    """A level series' characteristic values that set thresholds, in metres by name."""
    marks: dict[str, float] = {}
    values = series.get("characteristicValues")
    for entry in values if isinstance(values, list) else []:
        if not isinstance(entry, dict) or entry.get("shortname") not in GAUGE_MARKS:
            continue
        value = _number(entry.get("value"))
        if value is not None and entry.get("unit") == "cm":
            marks[GAUGE_MARKS[entry["shortname"]]] = round(value / 100, 2)
    return marks


def parse_station(item: object) -> dict[str, Any] | None:
    """Turn one station from the API into what the config entry keeps, or None.

    None when it has no coordinates or no water level in centimetres. `reporting` says
    whether the level has a current measurement, because a station can stay listed long
    after its gauge stops.
    """
    if not isinstance(item, dict):
        return None
    number = str(item.get("number") or "").strip()
    lat, lon = _number(item.get("latitude")), _number(item.get("longitude"))
    level = _series(item, LEVEL_SERIES)
    if not number or lat is None or lon is None or level is None or level.get("unit") != "cm":
        return None
    water = item.get("water")
    flow = _series(item, FLOW_SERIES)
    return {
        "station": number,
        "name": _name(item.get("longname") or item.get("shortname"), f"Station {number}"),
        "latitude": lat,
        "longitude": lon,
        "river": _name(water.get("longname") if isinstance(water, dict) else "", ""),
        "river_km": _number(item.get("km")),
        "agency": str(item.get("agency") or "").strip(),
        "has_flow": flow is not None and flow.get("unit") == "m³/s",
        "reporting": _latest(level) is not None,
        # Sensor keys of the extra measurements this gauge has, in a fixed order
        "extras": [
            key
            for code, (key, _, _) in EXTRA_SERIES.items()
            if _extra_factor(_series(item, code), code) is not None
        ],
        "gauge_marks": parse_gauge_marks(level),
    }


def parse_stations(payload: object) -> list[dict[str, Any]]:
    """Parse a station list, leaving out stations that have no usable water level."""
    stations = [parse_station(item) for item in payload] if isinstance(payload, list) else []
    return [station for station in stations if station]


def parse_current(payload: object) -> dict[str, Reading]:
    """A station's newest readings by short name, for those it has.

    "W" is in metres and "Q" in m³/s. Each extra measurement is under its sensor key (see
    EXTRA_SERIES), in the sensor's unit.
    """
    current: dict[str, Reading] = {}
    if not isinstance(payload, dict):
        return current
    if reading := _latest(_series(payload, LEVEL_SERIES), 0.01):
        current[LEVEL_SERIES] = reading
    if reading := _latest(_series(payload, FLOW_SERIES)):
        current[FLOW_SERIES] = reading
    for code, (key, _, _) in EXTRA_SERIES.items():
        series = _series(payload, code)
        factor = _extra_factor(series, code)
        if factor is not None and (reading := _latest(series, factor)):
            current[key] = reading
    return current


def parse_measurements(payload: object, factor: float = 1.0) -> list[Reading]:
    """Parse a series' measurements into readings, oldest first, scaled by factor."""
    readings: list[Reading] = []
    for item in payload if isinstance(payload, list) else []:
        if not isinstance(item, dict):
            continue
        value = _number(item.get("value"))
        if value is not None and (time := parse_time(str(item.get("timestamp", "")))):
            readings.append(Reading(time.astimezone(UTC), round(value * factor, 3)))
    return sorted(readings, key=lambda reading: reading.time)


class PegelonlineApi:
    """Async access to PEGELONLINE's REST API, without an account."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def _get_json(self, url: str, params: dict[str, str] | None = None) -> Any:
        try:
            async with self._session.get(url, params=params, timeout=TIMEOUT) as response:
                if response.status == HTTPStatus.NOT_FOUND:
                    raise StationNotFound(f"Not found: {url}")
                response.raise_for_status()
                return await response.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise WaterlevelError(f"Error fetching {url}: {err}") from err

    async def stations_near(
        self, latitude: float, longitude: float, distance_km: float
    ) -> list[dict[str, Any]]:
        """Stations with a water level within a distance, in the API's order."""
        params = {
            **_FULL,
            "latitude": f"{latitude:.5f}",
            "longitude": f"{longitude:.5f}",
            "radius": f"{distance_km:.1f}",
        }
        return parse_stations(await self._get_json(PEGELONLINE_STATIONS_URL, params))

    async def station(self, number: str) -> dict[str, Any]:
        """One station by its number. Raises StationNotFound if it has no water level."""
        payload = await self._get_json(PEGELONLINE_STATION_URL.format(station=number), _FULL)
        if (station := parse_station(payload)) is None:
            raise StationNotFound(f"No water level for station {number}")
        return station

    async def current(self, number: str) -> dict[str, Reading]:
        """A station's newest water level (metres), flow (m³/s) and extra measurements."""
        params = {"includeTimeseries": "true", "includeCurrentMeasurement": "true"}
        payload = await self._get_json(PEGELONLINE_STATION_URL.format(station=number), params)
        return parse_current(payload)

    async def recent_levels(self, number: str, period: str) -> list[Reading]:
        """A station's water levels (metres) over an ISO 8601 period such as PT3H."""
        url = PEGELONLINE_MEASUREMENTS_URL.format(station=number, series=LEVEL_SERIES)
        return parse_measurements(await self._get_json(url, {"start": period}), 0.01)
