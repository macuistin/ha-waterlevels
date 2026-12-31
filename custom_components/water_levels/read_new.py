"""Reading the stations just added, which were saved from their country's list alone.

A publisher can take many seconds to answer, so adding a station doesn't wait for it. Each is
read once its entry is set up, and storing what was read makes the entry load again, with its
sensors.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr

from .api import StationNotFound, WaterlevelError
from .const import (
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_SOURCE,
    CONF_STATION,
    CONF_STATION_NAME,
    CONF_TO_READ,
    DOMAIN,
)
from .country import CountryProvider, Found, device_key
from .look_up import AT_ONCE, LONGEST_WAIT
from .stations import Station, async_store_in_station, station_of, stations_of

_LOGGER = logging.getLogger(__name__)
# How soon a station that could not be read is tried again, which doubles up to LONGEST_WAIT
READ_AGAIN = timedelta(minutes=1)


def _waiting(entry: ConfigEntry[Any], providers: Mapping[str, CountryProvider]) -> list[Station]:
    return [
        station
        for station in stations_of(entry)
        if station.data.get(CONF_TO_READ) and station.data[CONF_SOURCE] in providers
    ]


@callback
def _async_show(
    hass: HomeAssistant,
    entry: ConfigEntry[Any],
    providers: Mapping[str, CountryProvider],
) -> None:
    """A device for each station that waits, so it is seen and can be removed meanwhile.

    Its entities join the same device once it has been read.
    """
    devices = dr.async_get(hass)
    for station in _waiting(entry, providers):
        devices.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={(DOMAIN, device_key(station))},
            name=station.data[CONF_STATION_NAME],
            manufacturer=providers[station.data[CONF_SOURCE]].coordinator_class.manufacturer,
        )


async def async_read_new_stations(
    hass: HomeAssistant,
    entry: ConfigEntry[Any],
    providers: Mapping[str, CountryProvider],
) -> None:
    """Read every station that waits for it, trying again until each has been."""
    _async_show(hass, entry, providers)
    turns = asyncio.Semaphore(AT_ONCE)

    async def _read(station: Station) -> tuple[Station, dict[str, Any] | None]:
        async with turns:
            return station, await _async_read(providers[station.data[CONF_SOURCE]], station)

    wait = READ_AGAIN
    while waiting := _waiting(entry, providers):
        read = await asyncio.gather(*(_read(station) for station in waiting))
        # Stored together, so that the entry loads again once and not for each station
        for station, fresh in read:
            if fresh is not None:
                _async_store_read(hass, entry, station.station_id, fresh)
        if all(fresh is not None for _, fresh in read):
            return
        await asyncio.sleep(wait.total_seconds())
        wait = min(wait * 2, LONGEST_WAIT)


async def _async_read(provider: CountryProvider, station: Station) -> dict[str, Any] | None:
    """What was read of a station, or None to try again later.

    Nothing to store for one the source no longer lists, which setup then looks up and reports.
    """
    data = station.data
    found = Found(
        provider.source,
        data[CONF_STATION],
        data[CONF_STATION_NAME],
        data.get(CONF_LATITUDE),
        data.get(CONF_LONGITUDE),
    )
    try:
        return await provider.async_station_data(found)
    except StationNotFound as err:
        _LOGGER.debug("Nothing to read of new station %s: %s", station.title, err)
        return None if await _async_is_listed(provider, found.ref) else {}
    except WaterlevelError as err:
        _LOGGER.debug("Could not read new station %s yet: %s", station.title, err)
        return None


async def _async_is_listed(provider: CountryProvider, ref: str) -> bool:
    try:
        return any(each.ref == ref for each in await provider.async_stations())
    except WaterlevelError:
        # Not known, so it is asked about again
        return True


def _async_store_read(
    hass: HomeAssistant, entry: ConfigEntry[Any], station_id: str, fresh: Mapping[str, Any]
) -> None:
    # As it is saved now, as it may have changed or gone while it was read
    saved = station_of(entry, station_id)
    if saved is None or CONF_TO_READ not in saved.data:
        return
    data = {**saved.data, **fresh}
    del data[CONF_TO_READ]
    async_store_in_station(hass, entry, station_id, data)
