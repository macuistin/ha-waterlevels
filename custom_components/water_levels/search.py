"""Finding stations: the map search every country shares, and each country's part in it.

A country says where it has stations (`bounds`), how to list them near a location
(`search`) and how to read one station before it is added (`probe`). The config flow and
the Add station flow do the rest, so adding a country adds no search or pick steps.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, field, replace
import logging
import math
from typing import Any

from homeassistant.const import CONF_RADIUS
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util.location import distance

from .api import WaterlevelApi, WaterlevelError
from .const import (
    CONF_AVAILABLE_SENSORS,
    CONF_FLOW_MEASURE,
    CONF_FLOW_TS,
    CONF_LATITUDE,
    CONF_LEVEL_MEASURE,
    CONF_LEVEL_TS,
    CONF_LONGITUDE,
    CONF_RLOI_ID,
    CONF_SOURCE,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    SOURCE_EA,
    SOURCE_OPW,
    SOURCE_SEPA,
    WATER_LEVEL,
)
from .ea_api import EnvironmentAgencyApi
from .providers import COUNTRY_NAMES, device_key
from .sepa_api import SepaApi

_LOGGER = logging.getLogger(__name__)
# The Environment Agency search is limited to this distance, in km
MAX_EA_DISTANCE_KM = 100
# Roughly the metres in a degree of latitude
METRES_PER_DEGREE = 111_000


class StationSilent(WaterlevelError):
    """The station is listed, but its gauge has no recent reading."""


@dataclass(frozen=True)
class Found:
    """A station from a country's list, and how far it is from a search location."""

    source: str
    ref: str
    name: str
    latitude: float | None
    longitude: float | None
    river: str = ""
    # The Environment Agency or SEPA station as their API gave it; empty for Ireland
    data: dict[str, Any] = field(default_factory=dict)
    distance: float = 0.0


def found_nearby(
    location: dict[str, Any], configured: set[str | None], stations: Iterable[Found]
) -> list[Found]:
    """The stations inside the search radius that aren't added yet, closest first."""
    nearby = []
    for station in stations:
        if device_key(station.source, station.ref) in configured:
            continue
        dist = distance(
            location[CONF_LATITUDE], location[CONF_LONGITUDE], station.latitude, station.longitude
        )
        if dist is not None and dist <= location[CONF_RADIUS]:
            nearby.append(replace(station, distance=dist))
    return sorted(nearby, key=lambda found: found.distance)


async def _search_ireland(hass: HomeAssistant, location: dict[str, Any]) -> Iterable[Found]:
    stations = await WaterlevelApi(async_get_clientsession(hass)).stations()
    return (Found(SOURCE_OPW, sid, name, lat, lon) for sid, (name, lat, lon) in stations.items())


async def _search_england(hass: HomeAssistant, location: dict[str, Any]) -> Iterable[Found]:
    stations = await EnvironmentAgencyApi(async_get_clientsession(hass)).stations_near(
        location[CONF_LATITUDE],
        location[CONF_LONGITUDE],
        min(location[CONF_RADIUS] / 1000, MAX_EA_DISTANCE_KM),
    )
    return (_found(SOURCE_EA, item) for item in stations)


async def _search_scotland(hass: HomeAssistant, location: dict[str, Any]) -> Iterable[Found]:
    stations = await SepaApi(async_get_clientsession(hass)).stations()
    return (_found(SOURCE_SEPA, item) for item in stations)


def _found(source: str, station: dict[str, Any]) -> Found:
    """A station from the Environment Agency or SEPA, as a Found."""
    return Found(
        source,
        station["station"],
        station["name"],
        station["latitude"],
        station["longitude"],
        station["river"],
        station,
    )


async def detect_station(
    api: WaterlevelApi, station: str, name_hint: str | None = None
) -> dict[str, Any]:
    """Probe an Irish station and build its subentry data.

    name_hint: preferred display name (e.g. from the river group picker).
    Falls back to the station page title, then to 'Station {station}'.
    """
    page_name, available = await api.detect_station(station)
    result: dict[str, Any] = {
        CONF_STATION: station,
        CONF_STATION_NAME: name_hint or page_name or f"Station {station}",
        CONF_AVAILABLE_SENSORS: available,
    }
    if coords := await api.station_coords(station):
        result[CONF_LATITUDE], result[CONF_LONGITUDE] = coords
    return result


async def _probe_ireland(hass: HomeAssistant, found: Found) -> dict[str, Any]:
    return await detect_station(
        WaterlevelApi(async_get_clientsession(hass)), found.ref, name_hint=found.name or None
    )


async def _probe_england(hass: HomeAssistant, found: Found) -> dict[str, Any]:
    # The station list leaves out some measures, so read the station itself
    api = EnvironmentAgencyApi(async_get_clientsession(hass))
    station = await api.station(found.ref)
    # A station can stay listed as active long after its gauge stops reporting
    if station["level_measure"] not in await api.latest():
        raise StationSilent(found.ref)
    available = [WATER_LEVEL] + (["discharge"] if station["flow_measure"] else [])
    details = {"status": "active"}
    if station["catchment"]:
        details["catchment"] = station["catchment"]
    return {
        CONF_SOURCE: SOURCE_EA,
        CONF_STATION: station["station"],
        CONF_STATION_NAME: station["name"],
        CONF_AVAILABLE_SENSORS: available,
        CONF_LATITUDE: station["latitude"],
        CONF_LONGITUDE: station["longitude"],
        CONF_LEVEL_MEASURE: station["level_measure"],
        CONF_FLOW_MEASURE: station["flow_measure"],
        CONF_RLOI_ID: station["rloi_id"],
        # The stage scale becomes the default flood thresholds (see thresholds.py)
        CONF_STATION_INFO: {"details": details, "levels": station["stage_scale"]},
    }


async def _probe_scotland(hass: HomeAssistant, found: Found) -> dict[str, Any]:
    level_ts, flow_ts = await SepaApi(async_get_clientsession(hass)).station_series(found.ref)
    station = found.data
    return {
        CONF_SOURCE: SOURCE_SEPA,
        CONF_STATION: station["station"],
        CONF_STATION_NAME: station["name"],
        CONF_AVAILABLE_SENSORS: [WATER_LEVEL] + (["discharge"] if flow_ts else []),
        CONF_LATITUDE: station["latitude"],
        CONF_LONGITUDE: station["longitude"],
        CONF_LEVEL_TS: level_ts,
        CONF_FLOW_TS: flow_ts,
        CONF_STATION_INFO: {"details": {"river": station["river"]} if station["river"] else {}},
    }


@dataclass(frozen=True)
class Country:
    """A country's part in finding and adding stations."""

    # Where it has stations: south, west, north, east. A search that doesn't reach this
    # box doesn't ask the country.
    bounds: tuple[float, float, float, float]
    # Every station that might be near the location. Raises WaterlevelError if it is down.
    search: Callable[[HomeAssistant, dict[str, Any]], Awaitable[Iterable[Found]]]
    # Read a station before it is added, and return its subentry data. Raises
    # StationNotFound, StationSilent or WaterlevelError.
    probe: Callable[[HomeAssistant, Found], Awaitable[dict[str, Any]]]
    # The flow's error keys for this country
    unreachable: str
    not_found: str


COUNTRIES: dict[str, Country] = {
    SOURCE_OPW: Country(
        (51.3, -10.8, 55.5, -5.9), _search_ireland, _probe_ireland, "cannot_connect",
        "station_not_found",
    ),
    SOURCE_EA: Country(
        (49.8, -6.5, 55.9, 1.9), _search_england, _probe_england, "england_unreachable",
        "england_station_not_found",
    ),
    SOURCE_SEPA: Country(
        (54.5, -8.8, 61.0, -0.6), _search_scotland, _probe_scotland, "scotland_unreachable",
        "scotland_station_not_found",
    ),
}  # fmt: skip


def reaches(bounds: tuple[float, float, float, float], location: dict[str, Any]) -> bool:
    """Whether a search circle touches a country's box, widened by the search radius."""
    south, west, north, east = bounds
    lat, lon = location[CONF_LATITUDE], location[CONF_LONGITUDE]
    lat_margin = location[CONF_RADIUS] / METRES_PER_DEGREE
    lon_margin = lat_margin / max(math.cos(math.radians(lat)), 0.01)
    return bool(
        south - lat_margin <= lat <= north + lat_margin
        and west - lon_margin <= lon <= east + lon_margin
    )


async def _search_country(
    hass: HomeAssistant, source: str, location: dict[str, Any], configured: set[str | None]
) -> list[Found]:
    return found_nearby(location, configured, await COUNTRIES[source].search(hass, location))


async def search(
    hass: HomeAssistant,
    sources: Iterable[str],
    location: dict[str, Any],
    configured: set[str | None],
) -> tuple[list[Found], bool]:
    """The stations of these countries near a location, closest first.

    Only the countries the search circle reaches are asked. A country that is down is
    skipped and logged. The second value is True when every country asked was down.
    """
    asked = [source for source in sources if reaches(COUNTRIES[source].bounds, location)]
    results = await asyncio.gather(
        *(_search_country(hass, source, location, configured) for source in asked),
        return_exceptions=True,
    )
    found: list[Found] = []
    failed = 0
    for source, result in zip(asked, results, strict=True):
        if isinstance(result, WaterlevelError):
            _LOGGER.warning("Failed to search %s: %s", COUNTRY_NAMES[source], result)
            failed += 1
        elif isinstance(result, BaseException):
            raise result
        else:
            found.extend(result)
    return sorted(found, key=lambda item: item.distance), bool(asked) and failed == len(asked)


def station_label(found: Found) -> str:
    """How a station reads in a list: name, river, number and distance."""
    river = f", {found.river}" if found.river else ""
    return f"{found.name}{river} ({found.ref}), {found.distance / 1000:.1f} km"


def label_with_country(found: Found) -> str:
    """A station's list label with its country, for lists that mix countries."""
    return f"{station_label(found)}, {COUNTRY_NAMES[found.source]}"
