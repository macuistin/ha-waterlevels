"""The stations an account follows, found among those this integration knows."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from dataclasses import dataclass
import logging

from homeassistant.core import HomeAssistant

from .api import WaterlevelError
from .country import COUNTRY_PROVIDERS, CountryProvider, Found, make_provider
from .providers import READ_HERE_ALL_THE_SAME
from .search import async_configured_ids, station_unique_id
from .service_country import ServiceCountryProvider

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class Followed:
    """The followed stations: those that can be added, and how many can't and why."""

    found: list[Found]
    added: int
    missing: int


def _sources_by_code() -> dict[str, str]:
    """This integration's source of each country the service names."""
    through = {
        provider.service_code: source
        for source, provider in COUNTRY_PROVIDERS.items()
        if issubclass(provider, ServiceCountryProvider)
    }
    return through | READ_HERE_ALL_THE_SAME


async def async_find_followed(hass: HomeAssistant, followed: Iterable[tuple[str, str]]) -> Followed:
    """Each followed station, in the order given. Raises WaterlevelError if none can be asked."""
    followed = list(followed)
    sources = _sources_by_code()
    wanted = {sources[code] for code, _ in followed if code in sources}
    providers = [make_provider(hass, source) for source in sorted(wanted)]
    listed = await asyncio.gather(*(_async_by_number(each) for each in providers))
    if providers and all(isinstance(each, WaterlevelError) for each in listed):
        raise next(each for each in listed if isinstance(each, WaterlevelError))
    known = {
        provider.source: stations
        for provider, stations in zip(providers, listed, strict=True)
        if not isinstance(stations, WaterlevelError)
    }
    configured = async_configured_ids(hass)
    found: list[Found] = []
    added = missing = 0
    for code, number in followed:
        station = known.get(sources.get(code, ""), {}).get(number)
        if station is None:
            missing += 1
        elif configured & _unique_ids(station):
            added += 1
        else:
            found.append(station)
    return Followed(found, added, missing)


async def _async_by_number(provider: CountryProvider) -> dict[str, Found] | WaterlevelError:
    """A country's stations by the number the service and the app know them by."""
    try:
        stations = await provider.async_stations()
    except WaterlevelError as err:
        _LOGGER.warning("Failed to look for followed stations in %s: %s", provider.source, err)
        return err
    if isinstance(provider, ServiceCountryProvider):
        return {str(found.data["id"]): found for found in stations}
    return {found.ref: found for found in stations}


def _unique_ids(station: Found) -> set[str | None]:
    """Every id the station may have been added under."""
    provider = COUNTRY_PROVIDERS[station.country]
    numbers = [station.ref]
    if issubclass(provider, ServiceCountryProvider):
        # A Finnish station had the number of each place that measures there
        numbers += [
            str(station.data[place]) for place in ("level", "flow") if place in station.data
        ]
    return {station_unique_id(station.country, number) for number in numbers}
