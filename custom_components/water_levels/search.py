"""The map search every country shares.

A country supplies one function, `CountryProvider.async_search`, which lists its stations
near a point. Everything else is here: the location form, sorting by distance, hiding the
stations the user already has and labelling the results, so every country searches the same
way.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from dataclasses import replace
import logging
import math
from typing import Any

from homeassistant.const import CONF_LOCATION, CONF_RADIUS
from homeassistant.core import HomeAssistant
from homeassistant.helpers.selector import LocationSelector, LocationSelectorConfig
from homeassistant.util.location import distance

# Home Assistant 2026.10 replaced voluptuous with probatio, which has the same API.
try:
    import probatio as vol
except ImportError:  # pragma: no cover - Home Assistant before 2026.10
    import voluptuous as vol  # type: ignore[no-redef]

from .api import WaterlevelError
from .const import CONF_LATITUDE, CONF_LONGITUDE
from .country import CountryProvider, Found

_LOGGER = logging.getLogger(__name__)
DEFAULT_NEARBY_RADIUS = 15000  # metres
# A search that opens in a country the home isn't in knows nothing of where the user wants
COUNTRY_START_RADIUS = 50000  # metres
# A list longer than this is unusable in a dropdown, and a wider search is rarely wanted
MAX_RESULTS = 200
METRES_PER_DEGREE = 111_000


def station_unique_id(country: str, ref: str) -> str:
    """The unique id of a station's subentry, to tell which stations are already added."""
    return f"{country}_{ref}"


def reaches(provider: type[CountryProvider], location: dict[str, Any]) -> bool:
    """Whether a search circle can touch a country, so a far-off country isn't asked."""
    if provider.bounds is None:
        return True
    south, west, north, east = provider.bounds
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


async def search_country(
    provider: CountryProvider, location: dict[str, Any], configured: set[str | None]
) -> list[Found]:
    """A country's stations near a location that aren't added yet, closest first.

    Raises WaterlevelError if the country's source can't be read.
    """
    stations = await provider.async_search(
        location[CONF_LATITUDE], location[CONF_LONGITUDE], location[CONF_RADIUS]
    )
    return found_nearby(location, configured, stations)[:MAX_RESULTS]


async def search_countries(
    providers: list[CountryProvider], location: dict[str, Any], configured: set[str | None]
) -> list[Found]:
    """The stations near a location in every country it can reach, closest first.

    A country that is down is skipped and logged. Raises WaterlevelError if every one failed.
    """
    reached = [provider for provider in providers if reaches(type(provider), location)]
    results = await asyncio.gather(
        *(search_country(provider, location, configured) for provider in reached),
        return_exceptions=True,
    )
    found: list[Found] = []
    failures: list[WaterlevelError] = []
    for provider, result in zip(reached, results, strict=True):
        if isinstance(result, WaterlevelError):
            _LOGGER.warning("Failed to search %s: %s", provider.country_name, result)
            failures.append(result)
        elif isinstance(result, BaseException):
            raise result
        else:
            found.extend(result)
    if failures and len(failures) == len(reached):
        raise failures[0]
    return sorted(found, key=lambda item: item.distance)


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


def start_location(hass: HomeAssistant, provider: type[CountryProvider] | None) -> dict[str, Any]:
    """Where a search opens: the home location, or inside the country when home is not."""
    home = {
        CONF_LATITUDE: hass.config.latitude,
        CONF_LONGITUDE: hass.config.longitude,
        CONF_RADIUS: DEFAULT_NEARBY_RADIUS,
    }
    if provider is None:
        return home
    areas = provider.home_areas or ((provider.bounds,) if provider.bounds else ())
    if not areas or any(
        south <= home[CONF_LATITUDE] <= north and west <= home[CONF_LONGITUDE] <= east
        for south, west, north, east in areas
    ):
        return home
    south, west, north, east = areas[0]
    latitude, longitude = provider.search_start or ((south + north) / 2, (west + east) / 2)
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
    user_input: dict[str, Any] | None,
    provider: type[CountryProvider] | None = None,
    suggested: dict[str, Any] | None = None,
) -> vol.Schema:
    """The location and radius form every search step shows.

    It opens at `suggested`, else where the user last searched, else at the home location
    (or inside the country, when one is given and home is outside it).
    """
    default = suggested or (user_input or {}).get(CONF_LOCATION) or start_location(hass, provider)
    return vol.Schema(
        {
            vol.Required(CONF_LOCATION, default=default): LocationSelector(
                LocationSelectorConfig(radius=True)
            ),
        }
    )


def station_label(found: Found, *, with_country: str | None = None) -> str:
    """How a station reads in a list: name, river, number and distance."""
    river = f", {found.river}" if found.river else ""
    label = f"{found.name}{river} ({found.ref}), {found.distance / 1000:.1f} km"
    return f"{label}, {with_country}" if with_country else label
