"""Client for Norwegian river data from NVE's HydAPI.

Everything that talks to hydapi.nve.no or parses its JSON lives here, so it can be tested
without Home Assistant. The parse_* functions are pure. HydAPI needs the user's own API key,
sent as `X-API-Key`. It was written from NVE's published API description and has never been
run against the live service, because that needs a key.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
import math
from typing import Any

import aiohttp

from ...api import Reading, StationNotFound, parse_time
from ...const import NVE_KEY_HEADER, NVE_URL
from ...country import get_json

# What HydAPI calls each parameter, the sensor it fills, and the units it may come in with
# (normalised by `_unit`) and the factor that turns each into ours
PARAMETERS: dict[int, tuple[str, dict[str, float]]] = {
    1000: ("0001", {"m": 1.0, "cm": 0.01}),
    1001: ("discharge", {"m3/s": 1.0, "l/s": 0.001}),
    1003: ("water_temperature", {"c": 1.0, "degc": 1.0}),
}
# Hourly means exist for every series, and the gauges' own readings come hourly or slower
RESOLUTION = "60"
# A station with no data newer than this is left out
SILENT_AFTER_DAYS = 7


def _number(raw: object) -> float | None:
    if isinstance(raw, bool) or not isinstance(raw, int | float) or not math.isfinite(raw):
        return None
    return float(raw)


def _unit(raw: object) -> str:
    """A unit written as HydAPI may write it, lower case without superscripts or degrees."""
    text = str(raw or "").strip().lower()
    return text.replace("³", "3").replace("^", "").replace("°", "").replace(" ", "")


def parse_series(payload: object, now: datetime) -> list[dict[str, Any]]:
    """Parse the series list into stations that have a recent level or discharge.

    A station's `sensors` are the sensor keys its series fill. A series with no end time is
    still running.
    """
    items = payload.get("data") if isinstance(payload, dict) else None
    cutoff = now - timedelta(days=SILENT_AFTER_DAYS)
    stations: dict[str, dict[str, Any]] = {}
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict) or item.get("parameter") not in PARAMETERS:
            continue
        station = str(item.get("stationId") or "")
        lat, lon = _number(item.get("latitude")), _number(item.get("longitude"))
        if not station or lat is None or lon is None:
            continue
        end = parse_time(str(item.get("serieTo") or ""))
        if end is not None and end < cutoff:
            continue
        mine = stations.setdefault(
            station,
            {
                "station": station,
                "name": str(item.get("stationName") or station).strip(),
                "latitude": lat,
                "longitude": lon,
                "sensors": [],
            },
        )
        key = PARAMETERS[item["parameter"]][0]
        if key not in mine["sensors"]:
            mine["sensors"].append(key)
    return sorted(
        (s for s in stations.values() if {"0001", "discharge"} & set(s["sensors"])),
        key=lambda s: s["station"],
    )


def parse_observations(payload: object) -> dict[str, list[Reading]]:
    """Parse the observations into {sensor key: readings, oldest first}.

    A series whose unit isn't one we know is left out.
    """
    items = payload.get("data") if isinstance(payload, dict) else None
    found: dict[str, list[Reading]] = {}
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict) or item.get("parameter") not in PARAMETERS:
            continue
        key, units = PARAMETERS[item["parameter"]]
        factor = units.get(_unit(item.get("unit")))
        if factor is None:
            continue
        for obs in item.get("observations") or []:
            value = _number(obs.get("value")) if isinstance(obs, dict) else None
            time = parse_time(str(obs.get("time") or "")) if isinstance(obs, dict) else None
            if value is not None and time is not None:
                found.setdefault(key, []).append(Reading(time, round(value * factor, 4)))
    return {key: sorted(readings, key=lambda r: r.time) for key, readings in found.items()}


class NveApi:
    """Async access to HydAPI with the user's key."""

    def __init__(self, session: aiohttp.ClientSession, key: Callable[[], str]) -> None:
        self._session = session
        self._key = key

    async def _get(self, path: str, params: dict[str, str | int] | None = None) -> Any:
        return await get_json(
            self._session, f"{NVE_URL}/{path}", params, headers={NVE_KEY_HEADER: self._key()}
        )

    async def check_key(self) -> None:
        """Ask for the parameter list, which any valid key may read."""
        await self._get("Parameters")

    async def stations(self, now: datetime) -> list[dict[str, Any]]:
        """Every station with a recent level or discharge.

        The Series call takes one parameter at a time, so each is asked for on its own, and
        only for series with data newer than the cut-off, which keeps the lists short.
        """
        since = (now - timedelta(days=SILENT_AFTER_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
        series: list[Any] = []
        for parameter in PARAMETERS:
            payload = await self._get("Series", {"Parameter": parameter, "DataFrom": since})
            items = payload.get("data") if isinstance(payload, dict) else None
            series.extend(items if isinstance(items, list) else [])
        return parse_series({"data": series}, now)

    async def readings(self, station: str, span: str = "P1D") -> dict[str, list[Reading]]:
        """A station's hourly readings over the last `span` (an ISO 8601 period)."""
        payload = await self._get(
            "Observations",
            {
                "StationId": station,
                "Parameter": ",".join(str(p) for p in PARAMETERS),
                "ResolutionTime": RESOLUTION,
                "ReferenceTime": f"{span}/",
            },
        )
        return parse_observations(payload)

    async def sensors(self, station: str) -> list[str]:
        """Which sensors a station has readings for. Raises StationNotFound if it has none."""
        found = await self.readings(station, f"P{SILENT_AFTER_DAYS}D")
        if not {"0001", "discharge"} & set(found):
            raise StationNotFound(f"No recent readings for station {station}")
        return [key for key, _ in PARAMETERS.values() if key in found]
