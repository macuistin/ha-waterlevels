"""What a country is here: a `CountryProvider`, registered in `COUNTRY_PROVIDERS`.

One config entry holds the stations of every country. Each station is a subentry that names its
country's source, with a device of its own under the country's device. The provider holds the
client all the stations of its country share. `migration.py` moves the entries of earlier
versions, one for each country or station, into that one entry.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
import logging
from typing import Any, ClassVar

import aiohttp
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .api import StationNotFound, WaterlevelError
from .const import (
    CONF_AVAILABLE_SENSORS,
    CONF_ENTRY_KIND,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_MEASUREMENTS,
    CONF_SENSORS_VERSION,
    CONF_SERIES,
    CONF_SERVICE_STATION,
    CONF_SOURCE,
    CONF_STATION,
    CONF_STATION_INFO,
    DOMAIN,
    ENTRY_KIND_COUNTRY,
    ENTRY_KIND_SHARED,
    SUBENTRY_STATION,
)
from .coordinator import StationCoordinator

_LOGGER = logging.getLogger(__name__)
TIMEOUT = aiohttp.ClientTimeout(total=30)


async def get_json(
    session: aiohttp.ClientSession,
    url: str,
    params: dict[str, str | int] | None = None,
    headers: dict[str, str] | None = None,
) -> Any:
    """Read a JSON document. Raises StationNotFound for a 404 and WaterlevelError otherwise."""
    try:
        async with session.get(url, params=params, headers=headers, timeout=TIMEOUT) as resp:
            if resp.status == 404:
                raise StationNotFound(f"Not found: {url}")
            resp.raise_for_status()
            return await resp.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        raise WaterlevelError(f"Error fetching {url}: {err}") from err


@dataclass(frozen=True)
class Found:
    """A station from a country's list, and how far it is from a search location."""

    country: str
    ref: str
    name: str
    latitude: float | None
    longitude: float | None
    river: str = ""
    # The station as the source's API gave it, for the provider to build its subentry from
    data: dict[str, Any] = field(default_factory=dict)
    distance: float = 0.0


class CountryProvider:
    """A country's source, shared by every station of its country entry.

    One instance lives for as long as the country entry is loaded. It holds whatever the
    stations share (a client, one cached latest-readings feed) and builds each station's
    coordinator. The config flow's map search calls `async_search`.
    """

    # The source's key: the entry's `source` and the prefix of every device key
    source: ClassVar[str]
    # English names for the country picker and the search results
    country_name: ClassVar[str]
    # The country's ISO 3166 code, which `hacs.json` lists
    country_code: ClassVar[str]
    # Who publishes the data, for the country device's manufacturer
    publisher: ClassVar[str]
    # The attribution sentence the publisher asks for, and its licence, shown when adding
    attribution: ClassVar[str]
    licence: ClassVar[str]
    # How its stations appear, and how they are read
    coordinator_class: ClassVar[type[StationCoordinator]]
    # (south, west, north, east) in degrees, a loose box around the country's stations. A
    # search of every country skips one the search circle can't reach. None is always searched.
    bounds: ClassVar[tuple[float, float, float, float] | None] = None
    # How far, in metres, an empty search looks for the nearest station to suggest
    nearest_reach: ClassVar[int] = 300_000
    # Raise this by one in any change that lets the country's stations have a sensor they
    # didn't. Each station is looked up again once at the next setup, so existing stations
    # get the sensor without being removed and added again (see `async_refresh_sensors`).
    sensors_version: ClassVar[int] = 1
    # How far, in metres, from its stored position a station is looked for again
    redetect_radius: ClassVar[int] = 2000

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        """The country's stations within `radius` metres of a point, with any distance unset.

        Raises WaterlevelError if the source can't be read.
        """
        raise NotImplementedError

    async def async_subentry_data(self, found: Found) -> dict[str, Any]:
        """What a station's subentry stores, from a search result.

        A country can look the station up here to learn which sensors it has. Raises
        StationNotFound when the station has nothing to read, and WaterlevelError if the
        source can't be read.
        """
        raise NotImplementedError

    async def async_redetect(self, subentry: ConfigSubentry) -> dict[str, Any] | None:
        """What `async_subentry_data` gives now for a station already added.

        None when the station can't be found again. Raises WaterlevelError when the source
        can't be read.
        """
        data = subentry.data
        latitude, longitude = data.get(CONF_LATITUDE), data.get(CONF_LONGITUDE)
        if latitude is None or longitude is None:
            return None
        for found in await self.async_search(latitude, longitude, self.redetect_radius):
            if found.ref == data[CONF_STATION]:
                return await self.async_subentry_data(found)
        return None

    def can_read(self, subentry: ConfigSubentry) -> bool:
        """Whether what a station stores is enough to read it."""
        return True

    def create_coordinator(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry[CountryRuntime],
        subentry: ConfigSubentry,
    ) -> StationCoordinator:
        return self.coordinator_class(hass, entry, subentry, self)


# Published levels that merge_sensors adds to a station already stored
LOW_LEVEL_KEYS = frozenset({"mnw"})


def merge_sensors(stored: Mapping[str, Any], fresh: Mapping[str, Any]) -> dict[str, Any]:
    """A station's stored data with the sensors a new look found added to it.

    Sensors and series are only ever added, so a gauge that is quiet today keeps what it
    had. Everything else the station stored, such as its name and thresholds, is kept.
    """
    sensors = list(stored.get(CONF_AVAILABLE_SENSORS, []))
    sensors += [key for key in fresh.get(CONF_AVAILABLE_SENSORS, []) if key not in sensors]
    merged = {**stored, CONF_AVAILABLE_SENSORS: sensors}
    # A low-water level the station didn't have before is added too. Every other published
    # level is kept as stored, because it feeds the flood thresholds the user may rely on.
    new_low = {
        key: value
        for key, value in (fresh.get(CONF_STATION_INFO) or {}).get("levels", {}).items()
        if key in LOW_LEVEL_KEYS
        and key not in (stored.get(CONF_STATION_INFO) or {}).get("levels", {})
    }
    if CONF_SERVICE_STATION in fresh:
        merged[CONF_SERVICE_STATION] = fresh[CONF_SERVICE_STATION]
    if new_low:
        info = dict(stored.get(CONF_STATION_INFO) or {})
        info["levels"] = {**info.get("levels", {}), **new_low}
        merged[CONF_STATION_INFO] = info
    for names in (CONF_SERIES, CONF_MEASUREMENTS):
        if names in fresh:
            merged[names] = {**fresh[names], **stored.get(names, {})}
    return merged


async def async_refresh_sensors(
    hass: HomeAssistant, entry: ConfigEntry[Any], provider: CountryProvider
) -> list[ConfigSubentry]:
    """Look again for the sensors of every station added before the provider's last change.

    A station stores its sensors when it is added, so without this a new sensor would reach
    only stations added afterwards. A station that can't be looked up now is tried again at
    the next setup, and the others are not held up. Returns the stations the provider's source
    doesn't have.
    """
    missing = []
    for subentry in station_subentries(entry):
        if station_source(entry, subentry) != provider.source:
            continue
        is_current = subentry.data.get(CONF_SENSORS_VERSION, 1) >= provider.sensors_version
        if is_current and provider.can_read(subentry):
            continue
        try:
            fresh = await provider.async_redetect(subentry)
        except WaterlevelError as err:
            _LOGGER.debug("Could not look again at %s station: %s", provider.source, err)
            continue
        if fresh is None:
            missing.append(subentry)
            continue
        data = {
            **merge_sensors(subentry.data, fresh),
            CONF_SENSORS_VERSION: provider.sensors_version,
        }
        hass.config_entries.async_update_subentry(entry, subentry, data=data)
    return missing


def make_provider(hass: HomeAssistant, source: str) -> CountryProvider:
    """A country's provider."""
    return COUNTRY_PROVIDERS[source](hass)


@dataclass
class CountryRuntime:
    """A loaded entry: a provider for each country and a coordinator for each station subentry."""

    providers: dict[str, CountryProvider]
    coordinators: dict[str, StationCoordinator] = field(default_factory=dict)


type CountryConfigEntry = ConfigEntry[CountryRuntime]

# The countries with a country entry, by source
COUNTRY_PROVIDERS: dict[str, type[CountryProvider]] = {}


def is_country_entry(entry: ConfigEntry[Any]) -> bool:
    """True for a country entry, false for a station entry."""
    return entry.data.get(CONF_ENTRY_KIND) == ENTRY_KIND_COUNTRY


def is_shared_entry(entry: ConfigEntry[Any]) -> bool:
    """True for the one entry that holds the stations of every country."""
    return entry.data.get(CONF_ENTRY_KIND) == ENTRY_KIND_SHARED


def holds_stations(entry: ConfigEntry[Any]) -> bool:
    """True for an entry with its stations as subentries, false for a station entry."""
    return is_shared_entry(entry) or is_country_entry(entry)


def station_source(entry: ConfigEntry[Any], subentry: ConfigSubentry) -> str:
    """The country a station is of: its own in the shared entry, else its entry's."""
    source: str = (subentry if is_shared_entry(entry) else entry).data[CONF_SOURCE]
    return source


def station_subentries(entry: ConfigEntry[Any]) -> list[ConfigSubentry]:
    """A country entry's station subentries."""
    return [sub for sub in entry.subentries.values() if sub.subentry_type == SUBENTRY_STATION]


def station_coordinators(entry: CountryConfigEntry) -> list[tuple[str, StationCoordinator]]:
    """Each station of a loaded entry that can be read, with its subentry id."""
    return list(entry.runtime_data.coordinators.items())


def country_device_key(source: str) -> str:
    """The identifier of a country's device, which its stations' devices sit under."""
    return f"country_{source}"


def async_register_country_device(
    hass: HomeAssistant, entry: CountryConfigEntry, provider: CountryProvider
) -> dr.DeviceEntry:
    """Create the country's device, so its stations' devices can sit under it."""
    return dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, country_device_key(provider.source))},
        entry_type=dr.DeviceEntryType.SERVICE,
        name=provider.country_name,
        manufacturer=provider.publisher,
    )


def async_remove_unused_countries(
    hass: HomeAssistant, entry: CountryConfigEntry, countries: Mapping[str, dr.DeviceEntry]
) -> None:
    """Remove the device of a country whose last station is gone from the shared entry."""
    registry = dr.async_get(hass)
    used = {device.id for device in countries.values()}
    unused = {(DOMAIN, country_device_key(source)) for source in COUNTRY_PROVIDERS}
    for device in dr.async_entries_for_config_entry(registry, entry.entry_id):
        if device.id not in used and device.identifiers & unused:
            registry.async_remove_device(device.id)


def async_link_station_devices(
    hass: HomeAssistant, entry: CountryConfigEntry, countries: Mapping[str, dr.DeviceEntry]
) -> None:
    """Put each station's device under its country's, once the platforms have made them.

    Set here and not in the entities' device info: `via_device` stops working in Home
    Assistant 2027.8, and the oldest version supported doesn't know its replacement there.
    """
    runtime = entry.runtime_data
    country_of = {
        runtime.coordinators[subentry.subentry_id].device_key: station_source(entry, subentry)
        for subentry in station_subentries(entry)
        if subentry.subentry_id in runtime.coordinators
    }
    registry = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(registry, entry.entry_id):
        for _, key in device.identifiers:
            if key in country_of:
                registry.async_update_device(device.id, via_device_id=countries[country_of[key]].id)
