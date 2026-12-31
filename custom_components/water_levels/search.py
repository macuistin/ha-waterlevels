"""The map search every country shares.

A country supplies one function, `CountryProvider.async_stations`, which lists its stations.
Everything else is here: the location form, sorting by distance, hiding the stations the user
already has and labelling the results, so every country searches the same way.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
import logging
import math
from typing import Any

from homeassistant.const import CONF_LOCATION, CONF_RADIUS
from homeassistant.core import HomeAssistant
from homeassistant.helpers.selector import (
    LocationSelector,
    LocationSelectorConfig,
    SelectOptionDict,
)
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util.location import distance

# Home Assistant 2026.10 replaced voluptuous with probatio, which has the same API.
try:
    import probatio as vol
except ImportError:  # pragma: no cover - Home Assistant before 2026.10
    import voluptuous as vol  # type: ignore[no-redef]

from .api import WaterlevelError
from .const import (
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_SOURCE,
    CONF_STATION,
    DOMAIN,
    SOURCE_OPW,
)
from .country import (
    COUNTRY_PROVIDERS,
    CountryProvider,
    Found,
    holds_stations,
)
from .outlines import Box
from .service_api import ServiceFull
from .stations import stations_of

_LOGGER = logging.getLogger(__name__)
DEFAULT_NEARBY_RADIUS = 15000  # metres
# A list longer than this is unusable in a dropdown, and a wider search is rarely wanted
MAX_RESULTS = 200
METRES_PER_DEGREE = 111_000
# No degree of latitude is shorter than this, wherever it is on Earth
SHORTEST_DEGREE = 110_500
# Closer than this, two gauges can be less than a kilometre apart
NEAR_KILOMETRES = 10


def station_unique_id(country: str, ref: str) -> str:
    """The unique id of a station, to tell which stations are already added."""
    return f"{country}_{ref}"


def reaches(provider: type[CountryProvider], location: dict[str, Any]) -> bool:
    """Whether a search circle can touch a country, so a far-off country isn't asked."""
    return provider.bounds is None or any(touches(box, location) for box in provider.bounds)


def touches(box: Box, location: dict[str, Any]) -> bool:
    """Whether a search circle can touch a box of (south, west, north, east) degrees."""
    south, west, north, east = box
    latitude: float = location[CONF_LATITUDE]
    longitude: float = location[CONF_LONGITUDE]
    reach: float = location[CONF_RADIUS] / METRES_PER_DEGREE
    # A degree of longitude shrinks towards the poles
    reach_east = reach / max(math.cos(math.radians(latitude)), 0.01)
    return (
        south - reach <= latitude <= north + reach
        and west - reach_east <= longitude <= east + reach_east
    )


def found_nearby(
    location: dict[str, Any], configured: set[str | None], stations: Iterable[Found]
) -> list[Found]:
    """The stations inside the search radius that aren't added yet, closest first."""
    nearby = []
    # Most of a country's stations are too far north or south, which needs no slow distance
    latitudes = location[CONF_RADIUS] / SHORTEST_DEGREE
    for station in stations:
        if station.latitude is None:
            continue
        if abs(station.latitude - location[CONF_LATITUDE]) > latitudes:
            continue
        if station_unique_id(station.country, station.ref) in configured:
            continue
        dist = distance(
            location[CONF_LATITUDE], location[CONF_LONGITUDE], station.latitude, station.longitude
        )
        if dist is not None and dist <= location[CONF_RADIUS]:
            nearby.append(replace(station, distance=dist))
    return sorted(nearby, key=lambda found: found.distance)


async def search_country_or_nearest(
    provider: CountryProvider, location: dict[str, Any], configured: set[str | None]
) -> tuple[list[Found], Found | None]:
    """A country's stations near a location and, when there are none, the nearest one.

    The nearest station tells the user how far off the search was, and where to look. It
    is None when every station is added already. Raises WaterlevelError if the
    country's source can't be read.
    """
    stations = await provider.async_stations()
    if found := found_nearby(location, configured, stations):
        return sorted(found, key=water_first)[:MAX_RESULTS], None
    nearest = found_nearby({**location, CONF_RADIUS: math.inf}, configured, stations)
    return [], min(nearest, key=water_first, default=None)


def async_configured_ids(hass: HomeAssistant) -> set[str | None]:
    """The unique ids of every station already added, as `station_unique_id` gives them."""
    ids: set[str | None] = set()
    for entry in hass.config_entries.async_entries(DOMAIN):
        ids.update(station.unique_id for station in stations_of(entry))
        if not holds_stations(entry):
            # A station that could not be moved under its country is still its own entry
            ids.add(
                station_unique_id(entry.data.get(CONF_SOURCE, SOURCE_OPW), entry.data[CONF_STATION])
            )
    return ids


def failure_reason(err: WaterlevelError) -> str:
    """The message for a source or a service that could not be read."""
    return "service_full" if isinstance(err, ServiceFull) else "country_unreachable"


@dataclass(frozen=True)
class MapSearch:
    """What a search gave: stations, or why there are none and where to look instead."""

    # By a key that tells the stations of every country apart
    found: dict[str, Found] = field(default_factory=dict)
    errors: dict[str, str] = field(default_factory=dict)
    placeholders: dict[str, str] = field(default_factory=dict)
    suggested: dict[str, Any] | None = None


async def async_search_map(
    hass: HomeAssistant,
    providers: list[CountryProvider],
    location: dict[str, Any],
    *,
    include_added: bool = False,
) -> MapSearch:
    """The stations near a location in every country it can reach, closest first.

    Those already added are left out, unless the caller shows them as added. A country that is
    down is skipped and logged, unless every one is.
    """
    configured = set() if include_added else async_configured_ids(hass)
    reached = [provider for provider in providers if reaches(type(provider), location)]
    results = await asyncio.gather(
        *(search_country_or_nearest(provider, location, configured) for provider in reached),
        return_exceptions=True,
    )
    found: list[Found] = []
    nearest: list[Found] = []
    failures: list[WaterlevelError] = []
    for provider, result in zip(reached, results, strict=True):
        if isinstance(result, WaterlevelError):
            _LOGGER.warning("Failed to search %s: %s", provider.country_name, result)
            failures.append(result)
        elif isinstance(result, BaseException):
            raise result
        else:
            found.extend(result[0])
            nearest.extend(item for item in result[1:] if item)
    if found:
        return MapSearch(found_by_key(found, MAX_RESULTS))
    if failures and len(failures) == len(reached):
        return MapSearch(errors={"base": failure_reason(failures[0])})
    if not nearest:
        return MapSearch(errors={"base": "no_nearby_stations"})
    closest = min(nearest, key=water_first)
    # Say how far off the search was, and move the map to the station
    return MapSearch(
        errors={"base": "nearest_station"},
        placeholders=nearest_placeholders(closest),
        suggested=around(closest),
    )


def water_first(found: Found) -> tuple[bool, float]:
    """The order of a list: rivers, lakes and the sea closest first, then places away from water."""
    return bool(found.away_from_water), found.distance


def found_by_key(found: list[Found], most: int) -> dict[str, Found]:
    """The first stations of a search, by a key no two countries share."""
    closest = sorted(found, key=water_first)[:most]
    return {f"{item.country}:{item.ref}": item for item in closest}


def start_location(hass: HomeAssistant) -> dict[str, Any]:
    """Where a search opens: at home."""
    return {
        CONF_LATITUDE: hass.config.latitude,
        CONF_LONGITUDE: hass.config.longitude,
        CONF_RADIUS: DEFAULT_NEARBY_RADIUS,
    }


def around(found: Found) -> dict[str, Any]:
    """A search circle on a station, to offer after a search that found nothing."""
    return {
        CONF_LATITUDE: found.latitude,
        CONF_LONGITUDE: found.longitude,
        CONF_RADIUS: DEFAULT_NEARBY_RADIUS,
    }


def nearest_placeholders(found: Found) -> dict[str, str]:
    """What the "nearest station" message says about the station."""
    river = f", {found.river}" if found.river else ""
    return {"nearest": f"{found.name}{river}", "distance": f"{found.distance / 1000:.0f}"}


def location_schema(
    hass: HomeAssistant,
    last: dict[str, Any],
    suggested: dict[str, Any] | None = None,
) -> vol.Schema:
    """The location and radius form every search step shows.

    It opens at `suggested`, else where the user searched `last`, else at the home location.
    """
    default = suggested or last or start_location(hass)
    return vol.Schema(
        {
            vol.Required(CONF_LOCATION, default=default): LocationSelector(
                LocationSelectorConfig(radius=True)
            ),
        }
    )


def station_options(
    found: dict[str, Found], sensor_names: dict[str, str]
) -> list[SelectOptionDict]:
    """The stations found, in their order, to pick from."""
    return [
        SelectOptionDict(value=key, label=station_label(item, sensor_names))
        for key, item in found.items()
    ]


def station_label(found: Found, sensor_names: dict[str, str]) -> str:
    """How a station reads in a list: name and river, then distance, country and number.

    One away from the water has what it measures in place of the river.
    """
    river = f", {found.river}" if found.river else ""
    if found.away_from_water:
        river = f" · {sensor_names.get(found.away_from_water, found.away_from_water)}"
    country = COUNTRY_PROVIDERS[found.country].country_name
    return f"{found.name}{river} · {distance_text(found.distance)} · {country} · {found.ref}"


async def async_sensor_names(hass: HomeAssistant, language: str = "") -> dict[str, str]:
    """The name of each sensor, by its translation key, in Home Assistant's language or another."""
    language = language or hass.config.language
    entities = await async_get_translations(hass, language, "entity", {DOMAIN})
    start, end = f"component.{DOMAIN}.entity.sensor.", ".name"
    return {
        key.removeprefix(start).removesuffix(end): name
        for key, name in entities.items()
        if key.startswith(start) and key.endswith(end)
    }


def distance_text(metres: float) -> str:
    """A distance as a list says it: to a tenth of a kilometre when it is close."""
    kilometres = metres / 1000
    return f"{kilometres:.1f} km" if kilometres < NEAR_KILOMETRES else f"{kilometres:.0f} km"
