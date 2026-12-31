"""Finding stations by the name of a river or a place, in the countries the user chooses."""

from __future__ import annotations

import asyncio
import logging
import math
from typing import Any
import unicodedata

from homeassistant.const import CONF_RADIUS
from homeassistant.core import HomeAssistant
from homeassistant.helpers.selector import SelectOptionDict

from .api import WaterlevelError
from .const import CONF_LATITUDE, CONF_LONGITUDE
from .country import COUNTRY_PROVIDERS, CountryProvider, Found, make_provider
from .search import (
    MapSearch,
    async_configured_ids,
    failure_reason,
    found_by_key,
    found_nearby,
    reaches,
)

_LOGGER = logging.getLogger(__name__)
# A list longer than this is no easier to read than the map
MAX_NAME_RESULTS = 50


def plain(text: str) -> str:
    """A name as it is compared: no accents and no capitals, so "Maas" finds "MAAS"."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(char for char in decomposed if not unicodedata.combining(char)).casefold()


def matches(query: str, found: Found) -> bool:
    """Whether every word typed is in the station's name or its river's."""
    names = plain(f"{found.name} {found.river}")
    return all(word in names for word in plain(query).split())


def home_countries(hass: HomeAssistant) -> list[str]:
    """The countries a name is looked for in until the user says otherwise: those of the home."""
    home = {
        CONF_LATITUDE: hass.config.latitude,
        CONF_LONGITUDE: hass.config.longitude,
        CONF_RADIUS: 0,
    }
    by_code = [
        source
        for source, provider in COUNTRY_PROVIDERS.items()
        if provider.country_code == hass.config.country
    ]
    return by_code or [
        source
        for source, provider in COUNTRY_PROVIDERS.items()
        if provider.bounds is not None and reaches(provider, home)
    ]


def country_options() -> list[SelectOptionDict]:
    """Every country, by name."""
    countries = sorted(COUNTRY_PROVIDERS.items(), key=lambda each: each[1].country_name)
    return [
        SelectOptionDict(value=source, label=provider.country_name)
        for source, provider in countries
    ]


async def _async_named(
    provider: CountryProvider, query: str, home: dict[str, Any], configured: set[str | None]
) -> list[Found]:
    """A country's stations with that name, but those in `configured`, with how far from home."""
    stations = await provider.async_stations()
    named = (station for station in stations if matches(query, station))
    return found_nearby(home, configured, named)


async def async_search_names(
    hass: HomeAssistant, sources: list[str], query: str, *, include_added: bool = False
) -> MapSearch:
    """The stations with a name in some countries, the closest to home first.

    Those already added are left out, unless the caller shows them as added. A country that is
    down is skipped and logged, unless every one is.
    """
    home = {
        CONF_LATITUDE: hass.config.latitude,
        CONF_LONGITUDE: hass.config.longitude,
        CONF_RADIUS: math.inf,
    }
    configured = set() if include_added else async_configured_ids(hass)
    providers = [make_provider(hass, source) for source in sources]
    results = await asyncio.gather(
        *(_async_named(provider, query, home, configured) for provider in providers),
        return_exceptions=True,
    )
    found: list[Found] = []
    failures: list[WaterlevelError] = []
    for provider, result in zip(providers, results, strict=True):
        if isinstance(result, WaterlevelError):
            _LOGGER.warning("Failed to search %s: %s", provider.country_name, result)
            failures.append(result)
        elif isinstance(result, BaseException):
            raise result
        else:
            found.extend(result)
    if found:
        return MapSearch(found_by_key(found, MAX_NAME_RESULTS))
    if failures and len(failures) == len(providers):
        return MapSearch(errors={"base": failure_reason(failures[0])})
    return MapSearch(errors={"base": "no_station_named"}, placeholders={"name": query.strip()})
