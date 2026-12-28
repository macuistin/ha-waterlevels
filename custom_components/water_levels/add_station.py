"""What every way of adding a station shares: reading it, the limit, and the entry it goes in."""

from __future__ import annotations

import logging
from types import MappingProxyType
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentry, ConfigSubentryData
from homeassistant.core import HomeAssistant

from .api import StationNotFound, WaterlevelError
from .const import (
    CONF_READ_BY,
    CONF_SENSORS_VERSION,
    CONF_SOURCE,
    CONF_STATION_NAME,
    DOMAIN,
    READ_BY_SERVICE,
    SHARED_ENTRY_UNIQUE_ID,
    SUBENTRY_STATION,
)
from .country import CountryProvider, Found, country_device_key, station_subentries
from .search import station_unique_id
from .service_api import ServiceFull, async_get_service
from .service_country import ServiceCountryProvider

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


def failure_reason(err: WaterlevelError) -> str:
    """The message for a source or a service that could not be read."""
    return "service_full" if isinstance(err, ServiceFull) else "country_unreachable"


def async_entry_for(hass: HomeAssistant, provider: CountryProvider) -> ConfigEntry[Any] | None:
    """The entry a country's stations go in, or None before the first one.

    Every country shares one, but a country that needs the user's own key has its own to hold it.
    """
    unique_id = (
        country_device_key(provider.source) if provider.needs_api_key else SHARED_ENTRY_UNIQUE_ID
    )
    return hass.config_entries.async_entry_for_domain_unique_id(DOMAIN, unique_id)


def _read_by_service(entry: ConfigEntry[Any] | None) -> int:
    """How many of an entry's stations the service reads."""
    if entry is None:
        return 0
    stations = station_subentries(entry)
    return sum(sub.data.get(CONF_READ_BY) == READ_BY_SERVICE for sub in stations)


async def _async_check_room(hass: HomeAssistant, provider: CountryProvider, adding: int) -> None:
    """Refuse more stations than the service reads for one home.

    Those a home already has are never taken away, and stations read from their publisher
    don't count.
    """
    if not isinstance(provider, ServiceCountryProvider):
        return
    most = await async_get_service(hass).max_stations()
    if _read_by_service(async_entry_for(hass, provider)) + adding > most:
        raise StationRefused("too_many_stations", limit=str(most))


async def async_read_stations(
    hass: HomeAssistant, provider: CountryProvider, found: list[Found]
) -> list[ConfigSubentryData]:
    """The subentries of the stations picked, once each has been read. Raises StationRefused."""
    try:
        await _async_check_room(hass, provider, len(found))
        return [await _async_read_station(provider, item) for item in found]
    except StationNotFound as err:
        raise StationRefused("station_no_data") from err
    except WaterlevelError as err:
        _LOGGER.warning("Failed to add a station in %s: %s", provider.country_name, err)
        raise StationRefused(failure_reason(err)) from err


async def _async_read_station(provider: CountryProvider, found: Found) -> ConfigSubentryData:
    data = await provider.async_subentry_data(found)
    return ConfigSubentryData(
        data={
            **data,
            CONF_SOURCE: provider.source,
            CONF_SENSORS_VERSION: provider.sensors_version,
        },
        subentry_type=SUBENTRY_STATION,
        title=station_title(found, data),
        unique_id=station_unique_id(provider.source, found.ref),
    )


def async_add_to_entry(
    hass: HomeAssistant, entry: ConfigEntry[Any], stations: list[ConfigSubentryData]
) -> None:
    """Add stations to an entry that exists."""
    for station in stations:
        hass.config_entries.async_add_subentry(
            entry,
            ConfigSubentry(
                data=MappingProxyType(dict(station["data"])),
                subentry_type=station["subentry_type"],
                title=station["title"],
                unique_id=station.get("unique_id"),
            ),
        )
