"""What a country is here: a `CountryProvider`, registered in `COUNTRY_PROVIDERS`.

One config entry holds the stations of every country. Each station names its country's source
and has a device of its own (`stations.py`). The provider holds the
client all the stations of its country share. `migration.py` moves the entries of earlier
versions, one for each country or station, into that one entry.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, ClassVar

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr

from .const import (
    CONF_ENTRY_KIND,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_SOURCE,
    CONF_STATION,
    DOMAIN,
    ENTRY_KIND_COUNTRY,
    ENTRY_KIND_SHARED,
)
from .coordinator import StationCoordinator
from .outlines import Box
from .read_beside import ReadBeside
from .stations import Station, async_forget_station

if TYPE_CHECKING:
    from .official_warnings import OfficialWarnings
    from .overflows import SewerOverflows


@dataclass(frozen=True)
class Found:
    """A station from a country's list, and how far it is from a search location."""

    country: str
    ref: str
    name: str
    latitude: float | None
    longitude: float | None
    river: str = ""
    # The station as the source's API gave it, for the provider to build what it stores from
    data: dict[str, Any] = field(default_factory=dict)
    distance: float = 0.0
    # The sensor of what it measures, for a rain gauge, a borehole or a weather station
    away_from_water: str = ""


class CountryProvider:
    """A country's source, shared by every one of its stations.

    One instance lives for as long as the entry is loaded. It holds whatever the
    stations share (a client, one cached latest-readings feed) and builds each station's
    coordinator. A search calls `async_stations`.
    """

    # The source's key: the entry's `source` and the prefix of every device key
    source: ClassVar[str]
    # English names for the country picker and the search results
    country_name: ClassVar[str]
    # The country's ISO 3166 code
    country_code: ClassVar[str]
    # Who publishes the data
    publisher: ClassVar[str]
    # The attribution sentence the publisher asks for, and its licence, shown when adding
    attribution: ClassVar[str]
    licence: ClassVar[str]
    # How its stations appear, and how they are read
    coordinator_class: ClassVar[type[StationCoordinator]]
    # Loose boxes around the country's stations, one for each part that stands apart. A search
    # skips a country the search circle can't reach. None is always searched.
    bounds: ClassVar[Sequence[Box] | None] = None
    # What the integration reads itself of a country the service reads, where the service may not
    beside_class: ClassVar[type[ReadBeside] | None] = None
    # Raise this by one in any change that lets the country's stations have a sensor they
    # didn't. Each station is looked up again once at the next setup, so existing stations
    # get the sensor without being removed and added again (see `look_up.py`).
    sensors_version: ClassVar[int] = 1

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def async_stations(self) -> list[Found]:
        """Every station of the country, with any distance unset.

        Raises WaterlevelError if the source can't be read.
        """
        raise NotImplementedError

    def measured_sensors(self, found: Found) -> list[str]:
        """The sensor keys of what a station found measures, where its list says."""
        return []

    def unread_station_data(self, found: Found) -> dict[str, Any] | None:
        """What a station stores before it has been read, from its list alone.

        It is read once the entry is set up, so adding it keeps nobody waiting. None for a
        country that reads a station before it is saved.
        """
        return None

    async def async_check_may_read(self, found: Found) -> None:
        """Ask, before a station is saved unread, whether it may be read at all.

        Raises TooManyChanges or ServiceFull where it may not. Nothing else is waited for.
        """

    async def async_station_data(self, found: Found) -> dict[str, Any]:
        """What a station stores, from a search result.

        A country can look the station up here to learn which sensors it has. Raises
        StationNotFound when the station has nothing to read, and WaterlevelError if the
        source can't be read.
        """
        raise NotImplementedError

    async def async_know_stations(self) -> None:
        """Ask for what looking up any of the country's stations needs, once for all of them.

        Raises WaterlevelError if the source can't be read.
        """

    async def async_redetect(self, station: Station) -> dict[str, Any] | None:
        """What `async_station_data` gives now for a station already added.

        None when the station can't be found again. Raises WaterlevelError when the source
        can't be read.
        """
        data = station.data
        latitude, longitude = data.get(CONF_LATITUDE), data.get(CONF_LONGITUDE)
        if latitude is None or longitude is None:
            return None
        for found in await self.async_stations():
            if found.ref == data[CONF_STATION]:
                return await self.async_station_data(found)
        return None

    def can_read(self, station: Station) -> bool:
        """Whether what a station stores is enough to read it."""
        return True

    def create_coordinator(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry[CountryRuntime],
        station: Station,
    ) -> StationCoordinator:
        return self.coordinator_class(hass, entry, station, self)


def make_provider(hass: HomeAssistant, source: str) -> CountryProvider:
    """A country's provider."""
    return COUNTRY_PROVIDERS[source](hass)


@dataclass
class CountryRuntime:
    """A loaded entry: a provider for each country and a coordinator for each station."""

    providers: dict[str, CountryProvider]
    coordinators: dict[str, StationCoordinator] = field(default_factory=dict)
    # None for an entry of an earlier version that holds no station the service reads
    official_warnings: OfficialWarnings | None = None
    overflows: SewerOverflows | None = None


type CountryConfigEntry = ConfigEntry[CountryRuntime]

# The countries there are, by source
COUNTRY_PROVIDERS: dict[str, type[CountryProvider]] = {}


def is_country_entry(entry: ConfigEntry[Any]) -> bool:
    """True for a country entry, false for a station entry."""
    return entry.data.get(CONF_ENTRY_KIND) == ENTRY_KIND_COUNTRY


def is_shared_entry(entry: ConfigEntry[Any]) -> bool:
    """True for the one entry that holds the stations of every country."""
    return entry.data.get(CONF_ENTRY_KIND) == ENTRY_KIND_SHARED


def holds_stations(entry: ConfigEntry[Any]) -> bool:
    """True for the shared entry or a country's of an earlier version, false for a station entry."""
    return is_shared_entry(entry) or is_country_entry(entry)


def station_coordinators(entry: CountryConfigEntry) -> list[tuple[str, StationCoordinator]]:
    """Each station of a loaded entry that can be read, with its id."""
    return list(entry.runtime_data.coordinators.items())


def device_key(station: Station) -> str:
    """The key of a station's device."""
    provider = COUNTRY_PROVIDERS.get(station.data[CONF_SOURCE])
    if provider is None:
        # Only a country the service described can go, and those have the usual key
        return f"{station.data[CONF_SOURCE]}_{station.data[CONF_STATION]}"
    return provider.coordinator_class.device_key_of(station.data[CONF_STATION])


@callback
def async_remove_station(hass: HomeAssistant, entry: ConfigEntry[Any], station: Station) -> None:
    """Remove a station with its device and entities."""
    registry = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(registry, entry.entry_id):
        if (DOMAIN, device_key(station)) in device.identifiers:
            registry.async_remove_device(device.id)
    async_forget_station(hass, entry, station.station_id)


COUNTRY_DEVICE_PREFIX = "country_"


def country_device_key(source: str) -> str:
    """The unique id of a country's entry in earlier versions, and of the device it had."""
    return f"{COUNTRY_DEVICE_PREFIX}{source}"


def async_remove_country_devices(hass: HomeAssistant, entry: CountryConfigEntry) -> None:
    """Remove the device each country had in earlier versions, which held no entity.

    A station's device was under its country's and stands by itself now. The first stations of
    Ireland were also registered as services, which is put right here.
    """
    registry = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(registry, entry.entry_id):
        if any(key.startswith(COUNTRY_DEVICE_PREFIX) for _, key in device.identifiers):
            registry.async_remove_device(device.id)
        elif device.via_device_id or device.entry_type:
            registry.async_update_device(device.id, via_device_id=None, entry_type=None)
