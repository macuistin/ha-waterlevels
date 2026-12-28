"""What every way of adding a station shares: reading it, the limit, and the entry it goes in."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .api import StationNotFound, WaterlevelError
from .const import (
    CONF_SENSORS_VERSION,
    CONF_SERVICE_STATION,
    CONF_SOURCE,
    CONF_STATION_NAME,
    DOMAIN,
    SHARED_ENTRY_UNIQUE_ID,
)
from .country import CountryProvider, Found
from .search import failure_reason, station_unique_id
from .service_api import async_get_service
from .service_country import ServiceCountryProvider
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


def _read_by_service(entry: ConfigEntry[Any] | None) -> int:
    """How many of an entry's stations the service reads."""
    if entry is None:
        return 0
    return sum(CONF_SERVICE_STATION in station.data for station in stations_of(entry))


async def _async_check_room(hass: HomeAssistant, providers: list[CountryProvider]) -> None:
    """Refuse more stations than the service reads for one home, given the provider of each.

    Those a home already has are never taken away, and stations read from their publisher
    don't count.
    """
    by_service = [each for each in providers if isinstance(each, ServiceCountryProvider)]
    if not by_service:
        return
    most = await async_get_service(hass).max_stations()
    if _read_by_service(async_shared_entry(hass)) + len(by_service) > most:
        raise StationRefused("too_many_stations", limit=str(most))


async def async_read_stations(
    hass: HomeAssistant, providers: Mapping[str, CountryProvider], found: list[Found]
) -> list[Station]:
    """The stations picked, once each has been read, ready to save. Raises StationRefused.

    `providers` has the provider of each country picked from, by its source.
    """
    try:
        await _async_check_room(hass, [providers[item.country] for item in found])
        return [await _async_read_station(providers[item.country], item) for item in found]
    except StationNotFound as err:
        raise StationRefused("station_no_data") from err
    except WaterlevelError as err:
        _LOGGER.warning("Failed to add a station: %s", err)
        raise StationRefused(failure_reason(err)) from err


async def _async_read_station(provider: CountryProvider, found: Found) -> Station:
    data = await provider.async_station_data(found)
    return Station(
        title=station_title(found, data),
        unique_id=station_unique_id(provider.source, found.ref),
        data={
            **data,
            CONF_SOURCE: provider.source,
            CONF_SENSORS_VERSION: provider.sensors_version,
        },
    )
