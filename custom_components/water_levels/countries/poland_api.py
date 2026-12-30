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

from ..api import Reading, StationNotFound, parse_time
from ..const import IMGW_BASE_URL, IMGW_STATION_URL
from ..publisher_client import get_json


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


# IMGW's numbers for what its observers see of the ice. The list is in its archive, in
# dane_hydrologiczne/dobowe/ZJAW_publiczne_format.txt. The archive also has a share of the
# surface in tenths, a column of its own that the current data doesn't have.
ICE_BY_CODE = {
    0: "none",
    1: "frazil_ice",
    2: "drifting_ice",
    3: "bank_ice",
    4: "ice_cover",
    5: "ice_jam",
    6: "bank_ice_and_frazil_ice",
    7: "bank_ice_and_drifting_ice",
    8: "frazil_ice_and_drifting_ice",
    9: "frazil_ice_jam",
    32: "bay_ice",
    41: "water_on_ice",
    42: "floating_ice",
    43: "rotten_ice",
}
# What each digit of IMGW's vegetation code means, as a share of the river's cross-section
_COVER = {0: 0.0, 1: 33.0, 2: 67.0, 3: 100.0}
# Sensor keys of the vegetation cover, from the code's hundreds, tens and units digit
VEGETATION_KEYS = (
    "submerged_vegetation_cover",
    "floating_vegetation_cover",
    "emergent_vegetation_cover",
)


def parse_ice(value: object, time: object) -> Reading | None:
    """IMGW's code for the kind of ice, or None for one that isn't in its list."""
    reading = _reading(value, time)
    return reading if reading and reading.value in ICE_BY_CODE else None


def parse_vegetation(value: object, time: object) -> dict[str, Reading]:
    """IMGW's three-digit vegetation code as covers in per cent, by sensor key.

    The hundreds digit is submerged, the tens floating and the units emergent vegetation,
    each 0 (none) to 3 (full). A code that doesn't fit gives nothing.
    """
    when = parse_time(str(time or ""))
    text = (
        str(value).strip() if isinstance(value, str | int) and not isinstance(value, bool) else ""
    )
    if when is None or not text.isdigit() or len(text) > 3:
        return {}
    digits = [int(digit) for digit in text.zfill(3)]
    if any(digit not in _COVER for digit in digits):
        return {}
    return {
        key: Reading(when, _COVER[digit])
        for key, digit in zip(VEGETATION_KEYS, digits, strict=True)
    }


def parse_station(item: object) -> dict[str, Any] | None:
    """Turn one station from the API into what the config entry keeps, or None.

    None when it has no id or coordinates. `level` and `flow` are the newest readings
    (None where the station has none), the level in metres and the flow in m³/s.
    `extras` holds the other measurements by sensor key: water temperature in °C, the
    code of the ice and the three vegetation covers in per cent, for those the station has.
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
    extras: dict[str, Reading] = {}
    if temperature := _reading(
        item.get("temperatura_wody"), item.get("temperatura_wody_data_pomiaru")
    ):
        extras["water_temperature"] = temperature
    if ice := parse_ice(item.get("zjawisko_lodowe"), item.get("zjawisko_lodowe_data_pomiaru")):
        extras["ice_cover"] = ice
    extras.update(
        parse_vegetation(
            item.get("zjawisko_zarastania"), item.get("zjawisko_zarastania_data_pomiaru")
        )
    )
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
        "extras": extras,
    }


def parse_stations(payload: object) -> list[dict[str, Any]]:
    """Parse the station list, leaving out stations that report no water level at all."""
    stations = [parse_station(item) for item in payload] if isinstance(payload, list) else []
    return [station for station in stations if station and station["level"]]


class ImgwApi:
    """Async access to IMGW-PIB's public hydrological data, without an account."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def stations(self) -> list[dict[str, Any]]:
        """Every station that reports a water level. IMGW has no search, so this is the lot."""
        return parse_stations(await get_json(self._session, IMGW_BASE_URL))

    async def station(self, ref: str) -> dict[str, Any]:
        """One station by its id. Raises StationNotFound if IMGW has no such station."""
        payload = await get_json(self._session, IMGW_STATION_URL.format(station=ref))
        # IMGW answers with a list of one station, and with an empty one for an unknown id
        if (
            station := parse_station(payload[0] if isinstance(payload, list) and payload else None)
        ) is None:
            raise StationNotFound(f"No IMGW station {ref}")
        return station
