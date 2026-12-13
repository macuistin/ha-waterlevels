"""Client for IMGW-PIB's public hydrological data (Poland).

Everything that talks to IMGW or parses its JSON lives here, so it can be tested without
Home Assistant. The parse_* functions are pure. IMGW publishes the data under its own terms
of use, which ask for an attribution (see IMGW_ATTRIBUTION in const.py).

IMGW reports water levels in centimetres above the gauge's zero and gives its timestamps
without a time zone. They are read as UTC: the newest reading of nearly every station is
under an hour old when read that way, and would be in the future if read as Polish time.
This is worth checking again in summer, when the two differ by two hours. Everything this
module returns is in metres.
"""

from __future__ import annotations

from typing import Any

import aiohttp

from .api import Reading, StationNotFound, WaterlevelError, parse_time
from .const import IMGW_BASE_URL, IMGW_STATION_URL

TIMEOUT = aiohttp.ClientTimeout(total=30)


def _float(raw: object) -> float | None:
    """A number or numeric string as a float, or None."""
    if isinstance(raw, bool) or not isinstance(raw, int | float | str):
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def _reading(value: object, time: object, factor: float = 1.0) -> Reading | None:
    """A reading from IMGW's value and time fields, or None if either is missing."""
    number = _float(value)
    when = parse_time(str(time or ""))
    if number is None or when is None:
        return None
    return Reading(when, round(number * factor, 3))


def parse_station(item: object) -> dict[str, Any] | None:
    """Turn one station from the API into what the config entry keeps, or None.

    None when it has no id or coordinates. `level` and `flow` are the newest readings
    (None where the station has none), the level in metres and the flow in m³/s.
    """
    if not isinstance(item, dict):
        return None
    ref = str(item.get("id_stacji") or "").strip()
    lat, lon = _float(item.get("lat")), _float(item.get("lon"))
    if not ref or lat is None or lon is None:
        return None
    levels: dict[str, float] = {}
    for key, name in (("stan_ostrzegawczy", "warning"), ("stan_alarmowy", "alarm")):
        value = _float(item.get(key))
        if value is not None and value > 0:
            levels[name] = round(value / 100, 2)
    return {
        "station": ref,
        "name": str(item.get("stacja") or f"Station {ref}").strip(),
        "latitude": lat,
        "longitude": lon,
        "river": str(item.get("rzeka") or "").strip().strip("-"),
        "voivodeship": str(item.get("wojewodztwo") or "").strip(),
        "levels": levels,
        "level": _reading(item.get("stan_wody"), item.get("stan_wody_data_pomiaru"), 0.01),
        "flow": _reading(item.get("przeplyw"), item.get("przeplyw_data")),
    }


def parse_stations(payload: object) -> list[dict[str, Any]]:
    """Parse the station list, leaving out stations that report no water level at all."""
    stations = [parse_station(item) for item in payload] if isinstance(payload, list) else []
    return [station for station in stations if station and station["level"]]


class ImgwApi:
    """Async access to IMGW-PIB's public hydrological data, without an account."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def _get_json(self, url: str) -> Any:
        try:
            async with self._session.get(url, timeout=TIMEOUT) as resp:
                if resp.status == 404:
                    raise StationNotFound(f"Not found: {url}")
                resp.raise_for_status()
                return await resp.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise WaterlevelError(f"Error fetching {url}: {err}") from err

    async def stations(self) -> list[dict[str, Any]]:
        """Every station that reports a water level. IMGW has no search, so this is the lot."""
        return parse_stations(await self._get_json(IMGW_BASE_URL))

    async def station(self, ref: str) -> dict[str, Any]:
        """One station by its id. Raises StationNotFound if IMGW has no such station."""
        payload = await self._get_json(IMGW_STATION_URL.format(station=ref))
        # IMGW answers with a list of one station, and with an empty one for an unknown id
        if (
            station := parse_station(payload[0] if isinstance(payload, list) and payload else None)
        ) is None:
            raise StationNotFound(f"No IMGW station {ref}")
        return station
