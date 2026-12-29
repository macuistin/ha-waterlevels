"""Client for Flemish river data from Waterinfo's KiWIS download service.

Everything that talks to download.waterinfo.be or parses its JSON lives here, so it can be
tested without Home Assistant. The parse_* functions are pure. The service needs no key. A
station is a set of time series, one for each measurement, and we read the 15-minute
validated-or-raw "P.15" series. Levels are metres above the Belgian TAW datum.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import math
from typing import Any

import aiohttp

from ..api import Reading, StationNotFound, parse_time
from ..const import WATERINFO_URL
from ..publisher_client import get_json

# Every KiWIS request names the service, so they share these
BASE_PARAMS: dict[str, str | int] = {
    "service": "kisters",
    "type": "queryServices",
    "format": "json",
}
# The 15-minute series each station reports in
SERIES_NAME = "P.15"
# A station whose newest reading is older than this is left out of the list
SILENT_AFTER_DAYS = 7
# The series each sensor reads: (parameter type, parameter name, unit), in the order we prefer
# them. A level is the gauge's own "H", or the water upstream of a weir ("Hopw"), the
# unspecified ("Honb") or downstream ("Hafw") level where it has no plain one
LEVEL_SERIES = (
    ("H", "H", "m"),
    ("H", "Hopw", "m"),
    ("H", "Honb", "m"),
    ("H", "Hafw", "m"),
)
OTHER_SERIES = {
    "discharge": ("Q", "Q", "m³/s"),
    "water_temperature": ("WT", "Tw", "°C"),
    "water_speed": ("v", "v", "m/s"),
    "ph": ("pH", "pH", "-"),
    "conductivity": ("EC", "EC", "µS/cm"),
    "oxygen": ("ODO", "ODO", "mg/l"),
    "rainfall": ("N", "N", "mm"),
}
# The thresholds a station publishes, as time series of their own, by the key they are kept under
THRESHOLD_SERIES = {
    "DrempelPrewaak": "prewaak",
    "DrempelWaak": "waak",
    "DrempelPrealarm": "prealarm",
    "DrempelAlarm": "alarm",
}
# A threshold last set longer ago than this is no longer in use
THRESHOLD_MAX_AGE = timedelta(days=730)
# How much recent record is read for a station's newest value and its trend
READ_PERIOD = "PT3H"
LEVEL_KEY = "0001"
DOWNSTREAM_KEY = "downstream_water_level"


def to_number(raw: object) -> float | None:
    if isinstance(raw, bool) or not isinstance(raw, int | float) or not math.isfinite(raw):
        return None
    return float(raw)


def to_float(raw: object) -> float | None:
    """A number the service sent as text."""
    try:
        return to_number(float(str(raw)))
    except ValueError:
        return None


def to_utc(raw: object) -> datetime | None:
    parsed = parse_time(str(raw or ""))
    return parsed.astimezone(UTC) if parsed else None


def table_rows(payload: object) -> list[dict[str, str]]:
    """The service's table (a header row, then rows) as one dict a row."""
    if not isinstance(payload, list) or not payload or not isinstance(payload[0], list):
        return []
    header = [str(name) for name in payload[0]]
    return [
        dict(zip(header, [str(cell) for cell in row], strict=False))
        for row in payload[1:]
        if isinstance(row, list)
    ]


def _river(name: str) -> str:
    """The water body of a station called "Place/Water" or "Place/Spot/Water", where it has one."""
    parts = [part.strip() for part in name.split("/")]
    return parts[-1] if len(parts) > 1 else ""


def parse_stations(payload: object, now: datetime) -> list[dict[str, Any]]:
    """Parse the time series list into the stations that have reported a level recently.

    Each station gets the series of every sensor it has, by sensor key. A station with
    no recent level is left out, as is one without a position.
    """
    cutoff = now - timedelta(days=SILENT_AFTER_DAYS)
    stations: dict[str, dict[str, Any]] = {}
    series: dict[str, dict[tuple[str, str, str], int]] = {}
    for row in table_rows(payload):
        station = row.get("station_no", "")
        newest = to_utc(row.get("to"))
        lat, lon = to_float(row.get("station_latitude")), to_float(row.get("station_longitude"))
        try:
            ts_id = int(row.get("ts_id", ""))
        except ValueError:
            continue
        if not station or newest is None or newest < cutoff or lat is None or lon is None:
            continue
        name = row.get("station_name", "").strip() or station
        stations.setdefault(
            station,
            {
                "station": station,
                "name": name,
                "river": _river(name),
                "latitude": round(lat, 6),
                "longitude": round(lon, 6),
            },
        )
        key = (row.get("parametertype_name", ""), row.get("stationparameter_name", ""))
        series.setdefault(station, {})[(*key, row.get("ts_unitsymbol", ""))] = ts_id
    found = []
    for station, info in stations.items():
        chosen = choose_series(series[station])
        if LEVEL_KEY in chosen:
            found.append({**info, "series": chosen})
    return sorted(found, key=lambda s: s["station"])


def choose_series(available: dict[tuple[str, str, str], int]) -> dict[str, int]:
    """The sensor each of a station's series feeds, as {sensor key: time series id}.

    The first level in LEVEL_SERIES is the Water Level. When that is the water upstream of a
    weir, the downstream level is kept as its own sensor.
    """
    chosen: dict[str, int] = {}
    for index, spec in enumerate(LEVEL_SERIES):
        if spec in available:
            chosen[LEVEL_KEY] = available[spec]
            downstream = LEVEL_SERIES[-1]
            if index and spec != downstream and downstream in available:
                chosen[DOWNSTREAM_KEY] = available[downstream]
            break
    for key, spec in OTHER_SERIES.items():
        if spec in available:
            chosen[key] = available[spec]
    return chosen


def parse_values(payload: object) -> dict[int, list[Reading]]:
    """Parse the time series values into {time series id: readings, oldest first}."""
    found: dict[int, list[Reading]] = {}
    for item in payload if isinstance(payload, list) else []:
        if not isinstance(item, dict):
            continue
        try:
            ts_id = int(item["ts_id"])
        except (KeyError, TypeError, ValueError):
            continue
        readings: dict[datetime, float] = {}
        for row in item.get("data") or []:
            if (
                isinstance(row, list)
                and len(row) >= 2
                and (time := to_utc(row[0])) is not None
                and (value := to_number(row[1])) is not None
            ):
                readings[time] = value
        found[ts_id] = [Reading(time, value) for time, value in sorted(readings.items())]
    return found


def parse_thresholds(series: object, latest: object, now: datetime) -> dict[str, float]:
    """The station's current thresholds, by their key in THRESHOLD_SERIES.

    `series` is the station's list of threshold time series and `latest` the newest value of
    each. A threshold nobody has set for two years is out of use and left out.
    """
    names = {
        int(row["ts_id"]): THRESHOLD_SERIES[row["ts_name"]]
        for row in table_rows(series)
        if row.get("ts_name") in THRESHOLD_SERIES
        and row.get("ts_unitsymbol") == "m"
        and row.get("ts_id", "").isdigit()
    }
    levels: dict[str, float] = {}
    for item in latest if isinstance(latest, list) else []:
        if not isinstance(item, dict):
            continue
        try:
            name = names.get(int(item["ts_id"]))
        except (KeyError, TypeError, ValueError):
            continue
        set_on = to_utc(item.get("timestamp"))
        value = to_number(item.get("ts_value"))
        if name and value is not None and set_on and now - set_on <= THRESHOLD_MAX_AGE:
            levels[name] = value
    return levels


class KiwisClient:
    """Async access to a KiWIS service, which Flanders and Wallonia both publish."""

    url: str
    datasource: int

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def _get(self, request: str, **params: str | int) -> Any:
        return await get_json(
            self._session,
            self.url,
            {**BASE_PARAMS, "datasource": self.datasource, "request": request, **params},
        )

    async def readings(
        self, series: dict[str, int], period: str = READ_PERIOD
    ) -> dict[str, list[Reading]]:
        """The recent readings of each of a station's sensors, oldest first."""
        payload = await self._get(
            "getTimeseriesValues",
            ts_id=",".join(str(ts_id) for ts_id in series.values()),
            period=period,
            returnfields="Timestamp,Value",
        )
        values = parse_values(payload)
        return {key: values.get(ts_id, []) for key, ts_id in series.items()}

    async def sensors(self, series: dict[str, int]) -> dict[str, int]:
        """The series of a station that have recent readings.

        Raises StationNotFound when the station has no recent level.
        """
        recent = await self.readings(series, f"P{SILENT_AFTER_DAYS}D")
        have = {key: ts_id for key, ts_id in series.items() if recent[key]}
        if LEVEL_KEY not in have:
            raise StationNotFound("No recent level readings for this station")
        return have


class WaterinfoApi(KiwisClient):
    """Async access to Waterinfo's KiWIS download service."""

    url = WATERINFO_URL
    datasource = 1

    async def stations(self, now: datetime) -> list[dict[str, Any]]:
        """Every station with a recent level, and the series of its sensors."""
        types = ",".join(sorted({spec[0] for spec in (*LEVEL_SERIES, *OTHER_SERIES.values())}))
        payload = await self._get(
            "getTimeseriesList",
            ts_name=SERIES_NAME,
            parametertype_name=types,
            metadata="false",
            returnfields=(
                "station_no,station_name,ts_id,station_latitude,station_longitude,"
                "parametertype_name,stationparameter_name,ts_unitsymbol,coverage"
            ),
        )
        return parse_stations(payload, now)

    async def thresholds(self, station: str, now: datetime) -> dict[str, float]:
        """The station's current thresholds, where it has any."""
        listing = await self._get(
            "getTimeseriesList",
            station_no=station,
            ts_name=",".join(THRESHOLD_SERIES),
            returnfields="ts_id,ts_name,ts_unitsymbol",
        )
        ids = [row["ts_id"] for row in table_rows(listing) if row.get("ts_id")]
        if not ids:
            return {}
        latest = await self._get(
            "getTimeseriesValueLayer",
            ts_id=",".join(ids),
            returnfields="ts_id,ts_value,timestamp",
        )
        return parse_thresholds(listing, latest, now)
