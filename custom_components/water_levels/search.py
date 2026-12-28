"""The map search every country shares.

A country supplies one function, `CountryProvider.async_search`, which lists its stations
near a point. Everything else is here: the location form, sorting by distance, hiding the
stations the user already has and labelling the results, so every country searches the same
way.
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
from .service_api import ServiceFull
from .stations import stations_of

_LOGGER = logging.getLogger(__name__)
DEFAULT_NEARBY_RADIUS = 15000  # metres
# A search that opens in a country the home isn't in knows nothing of where the user wants
COUNTRY_START_RADIUS = 50000  # metres
# A list longer than this is unusable in a dropdown, and a wider search is rarely wanted
MAX_RESULTS = 200
METRES_PER_DEGREE = 111_000
# Closer than this, two gauges can be less than a kilometre apart
NEAR_KILOMETRES = 10


def station_unique_id(country: str, ref: str) -> str:
    """The unique id of a station, to tell which stations are already added."""
    return f"{country}_{ref}"


def reaches(provider: type[CountryProvider], location: dict[str, Any]) -> bool:
    """Whether a search circle can touch a country, so a far-off country isn't asked."""
    return provider.bounds is None or touches(provider.bounds, location)


def touches(box: tuple[float, float, float, float], location: dict[str, Any]) -> bool:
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
    for station in stations:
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
    is None when even the wider look finds nothing. Raises WaterlevelError if the
    country's source can't be read.
    """
    latitude, longitude = location[CONF_LATITUDE], location[CONF_LONGITUDE]
    stations = await provider.async_search(latitude, longitude, location[CONF_RADIUS])
    if found := found_nearby(location, configured, stations)[:MAX_RESULTS]:
        return found, None
    anywhere = {**location, CONF_RADIUS: math.inf}
    # A source that lists all its stations has already given the nearest
    nearest = found_nearby(anywhere, configured, stations)
    if not nearest and location[CONF_RADIUS] < provider.nearest_reach:
        try:
            wider = await provider.async_search(latitude, longitude, provider.nearest_reach)
        except WaterlevelError:
            # The search itself worked, so the hint is only left out
            wider = []
        nearest = found_nearby(anywhere, configured, wider)
    return [], nearest[0] if nearest else None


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
    hass: HomeAssistant, providers: list[CountryProvider], location: dict[str, Any]
) -> MapSearch:
    """The stations near a location in every country it can reach, closest first.

    A country that is down is skipped and logged, unless every one is.
    """
    configured = async_configured_ids(hass)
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
    closest = min(nearest, key=_distance)
    # Say how far off the search was, and move the map to the station
    return MapSearch(
        errors={"base": "nearest_station"},
        placeholders=nearest_placeholders(closest),
        suggested=around(closest),
    )


def _distance(found: Found) -> float:
    return found.distance


def found_by_key(found: list[Found], most: int) -> dict[str, Found]:
    """The closest stations of a search, closest first, by a key no two countries share."""
    closest = sorted(found, key=_distance)[:most]
    return {f"{item.country}:{item.ref}": item for item in closest}


def start_location(hass: HomeAssistant, provider: type[CountryProvider] | None) -> dict[str, Any]:
    """Where a search opens: the home location, or inside the country when home is not."""
    home: dict[str, Any] = {
        CONF_LATITUDE: hass.config.latitude,
        CONF_LONGITUDE: hass.config.longitude,
        CONF_RADIUS: DEFAULT_NEARBY_RADIUS,
    }
    if provider is None or provider.bounds is None:
        return home
    south, west, north, east = provider.bounds
    if south <= hass.config.latitude <= north and west <= hass.config.longitude <= east:
        return home
    latitude, longitude = (south + north) / 2, (west + east) / 2
    return {
        CONF_LATITUDE: latitude,
        CONF_LONGITUDE: longitude,
        CONF_RADIUS: COUNTRY_START_RADIUS,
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
    provider: type[CountryProvider] | None = None,
    suggested: dict[str, Any] | None = None,
) -> vol.Schema:
    """The location and radius form every search step shows.

    It opens at `suggested`, else where the user searched `last`, else at the home location
    (or inside the country, when one is given and home is outside it).
    """
    default = suggested or last or start_location(hass, provider)
    return vol.Schema(
        {
            vol.Required(CONF_LOCATION, default=default): LocationSelector(
                LocationSelectorConfig(radius=True)
            ),
        }
    )


def station_options(found: dict[str, Found]) -> list[SelectOptionDict]:
    """The stations found, closest first, to pick from."""
    return [SelectOptionDict(value=key, label=station_label(item)) for key, item in found.items()]


def station_label(found: Found) -> str:
    """How a station reads in a list: name and river, then distance, country and number."""
    river = f", {found.river}" if found.river else ""
    country = COUNTRY_PROVIDERS[found.country].country_name
    return f"{found.name}{river} · {distance_text(found.distance)} · {country} · {found.ref}"


def distance_text(metres: float) -> str:
    """A distance as a list says it: to a tenth of a kilometre when it is close."""
    kilometres = metres / 1000
    return f"{kilometres:.1f} km" if kilometres < NEAR_KILOMETRES else f"{kilometres:.0f} km"
