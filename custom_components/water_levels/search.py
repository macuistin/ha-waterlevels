"""The map search every country shares.

A country supplies one function, `CountryProvider.async_search`, which lists its stations
near a point. Everything else is here: the location form, sorting by distance, hiding the
stations the user already has and labelling the results, so every country searches the same
way.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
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

from .const import CONF_LATITUDE, CONF_LONGITUDE
from .country import CountryProvider, Found

DEFAULT_NEARBY_RADIUS = 15000  # metres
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


def location_schema(hass: HomeAssistant, user_input: dict[str, Any] | None) -> vol.Schema:
    """The location and radius form every search step shows (the home location by default)."""
    default = (user_input or {}).get(CONF_LOCATION) or {
        CONF_LATITUDE: hass.config.latitude,
        CONF_LONGITUDE: hass.config.longitude,
        CONF_RADIUS: DEFAULT_NEARBY_RADIUS,
    }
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
