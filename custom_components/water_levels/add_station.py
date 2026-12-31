"""What every way of adding a station shares: its data, the limit, and the entry it goes in."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .api import StationNotFound, TooManyChanges, WaterlevelError
from .const import (
    CONF_SENSORS_VERSION,
    CONF_SOURCE,
    CONF_STATION_NAME,
    CONF_WANTS_PAST_MONTH,
    DOMAIN,
    SHARED_ENTRY_UNIQUE_ID,
)
from .country import CountryProvider, Found
from .look_up import AT_ONCE
from .search import station_unique_id
from .service_api import ServiceFull
from .station_limit import async_most_stations, count_read_by_service
from .stations import Station, stations_of

_LOGGER = logging.getLogger(__name__)


class StationRefused(Exception):
    """A station can't be added. `reason` is the key of the message the step shows."""

    def __init__(self, reason: str, **placeholders: str) -> None:
        super().__init__(reason)
        self.reason = reason
        self.placeholders = placeholders


def station_title(found: Found, data: dict[str, Any]) -> str:
    """A station's title in its entry's list: its name, with its river when known."""
    # A station typed in by its number has no name until the source is asked
    name = found.name or data[CONF_STATION_NAME]
    return f"{name}, {found.river}" if found.river else name


def async_shared_entry(hass: HomeAssistant) -> ConfigEntry[Any] | None:
    """The entry that every country's stations go in, or None before the first one."""
    return hass.config_entries.async_entry_for_domain_unique_id(DOMAIN, SHARED_ENTRY_UNIQUE_ID)


async def _async_check_room(hass: HomeAssistant, more: list[str]) -> None:
    """Refuse more stations than the service reads for one home, given the country of each.

    Those a home already has are never taken away, and stations read from their publisher
    don't count.
    """
    if not (added := count_read_by_service(more)):
        return
    entry = async_shared_entry(hass)
    had = [station.data[CONF_SOURCE] for station in stations_of(entry)] if entry else []
    most = await async_most_stations(hass, entry)
    if count_read_by_service(had) + added > most:
        raise StationRefused("too_many_stations", limit=str(most))


async def async_read_stations(
    hass: HomeAssistant, providers: Mapping[str, CountryProvider], found: list[Found]
) -> list[Station]:
    """The stations picked, ready to save. Raises StationRefused.

    A station of a country the service reads is saved from its list and read later
    (`read_new.py`). Any other is read first.

    `providers` has the provider of each country picked from, by its source.
    """
    try:
        await _async_check_room(hass, [item.country for item in found])
        return await _async_read_together(providers, found)
    except TooManyChanges as err:
        raise StationRefused("too_many_changes") from err


async def _async_read_together(
    providers: Mapping[str, CountryProvider], found: list[Found]
) -> list[Station]:
    """Read the stations a few at a time. Raises the error of the first that can't be read."""
    turns = asyncio.Semaphore(AT_ONCE)

    async def _read(item: Found) -> Station:
        async with turns:
            return await _async_read_or_refuse(providers[item.country], item)

    results = await asyncio.gather(*(_read(item) for item in found), return_exceptions=True)
    stations = []
    for result in results:
        if isinstance(result, BaseException):
            raise result
        stations.append(result)
    return stations


async def _async_read_or_refuse(provider: CountryProvider, found: Found) -> Station:
    """A station that can't be read is named, as several may have been ticked."""
    name = f"{found.name}, {found.river}" if found.name and found.river else found.name or found.ref
    try:
        return await _async_read_station(provider, found)
    except TooManyChanges:
        raise
    except ServiceFull as err:
        _LOGGER.warning("Failed to add station %s: %s", name, err)
        raise StationRefused("service_full") from err
    except StationNotFound as err:
        _LOGGER.warning("Failed to add station %s: %s", name, err)
        raise StationRefused("station_no_data", station=name) from err
    except WaterlevelError as err:
        _LOGGER.warning("Failed to add station %s: %s", name, err)
        raise StationRefused("station_unread", station=name) from err


async def _async_read_station(provider: CountryProvider, found: Found) -> Station:
    if data := provider.unread_station_data(found):
        await provider.async_check_may_read(found)
    else:
        data = await provider.async_station_data(found)
    return Station(
        title=station_title(found, data),
        unique_id=station_unique_id(provider.source, found.ref),
        data={
            **data,
            CONF_SOURCE: provider.source,
            CONF_SENSORS_VERSION: provider.sensors_version,
            CONF_WANTS_PAST_MONTH: True,
        },
    )
