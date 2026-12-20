"""Client for Walloon river data from the SPW's hydrometry portal (a KiWIS service).

Everything that talks to hydrometrie.wallonie.be or parses its JSON lives here, so it can be
tested without Home Assistant. The parse_* functions are pure. The service needs no key. A
station is a set of time series. We read the validated 10-minute level ("Production"), discharge
water temperature and battery voltage. Levels are metres on the gauge's own zero.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from ...const import SPW_URL
from ..flanders.api import (
    LEVEL_KEY,
    SILENT_AFTER_DAYS,
    KiwisClient,
    table_rows,
    to_float,
    to_number,
    to_utc,
)

LEVEL_SERIES = "02b-Hauteur.10min.Production"
FLOW_SERIES = "02b-Debit.10min"
# The water temperature ("Température Eau") is a 10-minute series at most stations and a 5-minute
# one at a few; no station has both. The air temperature series are left out
TEMPERATURE_SERIES = ("02b-Temperature.10min.Production", "02b-Temperature.5min.Production")
# The datalogger's battery, in volts, at about 20 gauges. It has no validated series, so this is
# the logger's own 10-minute one. The 5-minute "Tension batterie" series hold no values
BATTERY_SERIES = "02a-Batterie.10min.Original"
SERIES = {
    LEVEL_SERIES: LEVEL_KEY,
    FLOW_SERIES: "discharge",
    **dict.fromkeys(TEMPERATURE_SERIES, "water_temperature"),
    BATTERY_SERIES: "0003",
}
# The station's alarm thresholds, by the key they are kept under. They are fixed levels, so
# their values carry a placeholder time and are not aged
THRESHOLD_SERIES = {
    "9994-Hauteur.Alarme.Seuil1": "seuil1",
    "9995-Hauteur.Alarme.Seuil2": "seuil2",
    "9996-Hauteur.Alarme.Seuil3": "seuil3",
    "9997-Hauteur.Alarme.Seuil4": "seuil4",
}


def parse_stations(payload: object, now: datetime) -> list[dict[str, Any]]:
    """Parse the time series list into the stations that have reported a level recently.

    Each station gets its level and, where it measures one, its discharge. A station with no
    recent level is left out, as is one without a position.
    """
    cutoff = now - timedelta(days=SILENT_AFTER_DAYS)
    stations: dict[str, dict[str, Any]] = {}
    series: dict[str, dict[str, int]] = {}
    for row in table_rows(payload):
        station, key = row.get("station_no", ""), SERIES.get(row.get("ts_name", ""))
        newest = to_utc(row.get("to"))
        lat, lon = to_float(row.get("station_latitude")), to_float(row.get("station_longitude"))
        try:
            ts_id = int(row.get("ts_id", ""))
        except ValueError:
            continue
        if not station or not key or newest is None or newest < cutoff:
            continue
        if lat is None or lon is None:
            continue
        name = row.get("station_name", "").strip() or station
        stations.setdefault(
            station,
            {
                "station": station,
                "name": name,
                "river": "",
                "latitude": round(lat, 6),
                "longitude": round(lon, 6),
            },
        )
        series.setdefault(station, {})[key] = ts_id
    return sorted(
        (
            {**info, "series": series[station]}
            for station, info in stations.items()
            if LEVEL_KEY in series[station]
        ),
        key=lambda s: s["station"],
    )


def parse_thresholds(series: object, latest: object) -> dict[str, float]:
    """The station's alarm thresholds, by their key in THRESHOLD_SERIES.

    `series` is the station's list of threshold time series and `latest` the value of each.
    A threshold the station doesn't have has no value.
    """
    names = {
        int(row["ts_id"]): THRESHOLD_SERIES[row["ts_name"]]
        for row in table_rows(series)
        if row.get("ts_name") in THRESHOLD_SERIES and row.get("ts_id", "").isdigit()
    }
    levels: dict[str, float] = {}
    for item in latest if isinstance(latest, list) else []:
        if not isinstance(item, dict):
            continue
        try:
            name = names.get(int(item["ts_id"]))
        except (KeyError, TypeError, ValueError):
            continue
        value = to_number(item.get("ts_value"))
        if name and value is not None:
            levels[name] = value
    return levels


class SpwApi(KiwisClient):
    """Async access to the SPW's hydrometry KiWIS service."""

    url = SPW_URL
    datasource = 0

    async def stations(self, now: datetime) -> list[dict[str, Any]]:
        """Every station with a recent level, and the series of its sensors."""
        payload = await self._get(
            "getTimeseriesList",
            station_no="*",
            ts_name=",".join(SERIES),
            metadata="false",
            returnfields=(
                "station_no,station_name,ts_id,ts_name,station_latitude,station_longitude,coverage"
            ),
        )
        return parse_stations(payload, now)

    async def thresholds(self, station: str, now: datetime) -> dict[str, float]:
        """The station's alarm thresholds, where it has any."""
        listing = await self._get(
            "getTimeseriesList",
            station_no=station,
            ts_name=",".join(THRESHOLD_SERIES),
            returnfields="ts_id,ts_name",
        )
        ids = [row["ts_id"] for row in table_rows(listing) if row.get("ts_id")]
        if not ids:
            return {}
        latest = await self._get(
            "getTimeseriesValueLayer",
            ts_id=",".join(ids),
            returnfields="ts_id,ts_value",
        )
        return parse_thresholds(listing, latest)
