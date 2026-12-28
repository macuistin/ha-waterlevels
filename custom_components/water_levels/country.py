"""Country entries: one config entry per country, with each station as a subentry.

A country entry is one country: it owns the client every station of that country shares,
and each station is a config subentry with its own device, linked to the country's device.
A country supplies a `CountryProvider`, and registers it in `COUNTRY_PROVIDERS`.

Before country entries every station was its own entry. `migration.py` moves those under
their country when Home Assistant starts, and one that can't be moved keeps working as a
station entry.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
import logging
from typing import Any, ClassVar

import aiohttp
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import device_registry as dr
from homeassistant.util import dt as dt_util

from .api import Reading, StationNotFound, WaterlevelAuthError, WaterlevelError
from .const import (
    CONF_AVAILABLE_SENSORS,
    CONF_ENTRY_KIND,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_MEASUREMENTS,
    CONF_READ_BY,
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
    THRESHOLD_ENTITIES,
)
from .coordinator import (
    LATEST_FEED_TTL,
    TREND_WINDOW,
    StationCoordinator,
    WaterlevelConfigEntry,
    trend_rate,
)

_LOGGER = logging.getLogger(__name__)
TIMEOUT = aiohttp.ClientTimeout(total=30)


async def get_json(
    session: aiohttp.ClientSession,
    url: str,
    params: dict[str, str | int] | None = None,
    headers: dict[str, str] | None = None,
) -> Any:
    """Read a JSON document.

    Raises StationNotFound for a 404, WaterlevelAuthError when the source refuses the key
    (401 or 403) and WaterlevelError otherwise.
    """
    try:
        async with session.get(url, params=params, headers=headers, timeout=TIMEOUT) as resp:
            if resp.status == 404:
                raise StationNotFound(f"Not found: {url}")
            if resp.status in (401, 403):
                raise WaterlevelAuthError(f"The key was refused by {url}")
            resp.raise_for_status()
            return await resp.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        raise WaterlevelError(f"Error fetching {url}: {err}") from err


class SharedFetch[T]:
    """One fetch that every station of a country shares, at most once per LATEST_FEED_TTL.

    Stations ask for it in turn and the first one that finds it out of date fetches. When a
    fetch fails the last good copy stays, so a broken feed doesn't blank the stations and
    isn't retried by each of them. A refused API key is raised to the caller instead.
    """

    def __init__(self, fetch: Callable[[], Awaitable[T]], empty: T) -> None:
        self._fetch = fetch
        self._data = empty
        self._fetched: datetime | None = None
        self._lock = asyncio.Lock()

    async def get(self) -> T:
        """The shared data, fetched again if it is out of date."""
        async with self._lock:
            now = dt_util.utcnow()
            if self._fetched is None or now - self._fetched >= LATEST_FEED_TTL:
                # Set before fetching so a broken feed isn't retried by every station
                self._fetched = now
                try:
                    self._data = await self._fetch()
                except WaterlevelAuthError:
                    # A refused key isn't an outage: the stations must ask for a new one
                    raise
                except WaterlevelError as err:
                    _LOGGER.debug("Shared feed unavailable: %s", err)
        return self._data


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


class CountryStationCoordinator(StationCoordinator):
    """What every country entry's station shares, on top of `StationCoordinator`.

    A country's coordinator sets `source`, reads its station from `self.entry_data` and
    the country's shared client from `self.provider`, and fills `_async_update_data`.
    """

    source: ClassVar[str]

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry[CountryRuntime],
        subentry: ConfigSubentry,
        provider: CountryProvider,
    ) -> None:
        self.provider = provider
        super().__init__(hass, entry, subentry)
        # The newest levels seen, for a source that gives only the latest reading
        self._history: list[Reading] = []

    @property
    def device_key(self) -> str:
        """The source's prefix keeps keys from colliding with any other source's."""
        return f"{self.source}_{self.station}"

    @property
    def device_model(self) -> str:
        return "River gauge station"

    @property
    def configuration_url(self) -> str | None:
        return None

    def default_thresholds(self) -> tuple[dict[str, float | None], str]:
        """No fixed fallback: every gauge measures from its own datum.

        The flood entities stay unknown until the user sets thresholds, unless the country
        publishes the station's own and says so by overriding this.
        """
        return {key: None for key in THRESHOLD_ENTITIES}, "fallback"

    def trend_from_seen(self, level: Reading | None) -> float | None:
        """The trend in m/h from the levels seen since Home Assistant started.

        For a source that gives only the newest reading. Pass each update's level; it is
        None until there are enough readings.
        """
        if level is not None and all(seen.time != level.time for seen in self._history):
            self._history = sorted([*self._history, level], key=lambda reading: reading.time)
            newest = self._history[-1].time
            self._history = [r for r in self._history if r.time >= newest - TREND_WINDOW]
        return trend_rate(self._history)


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
    # Ireland, England and Scotland keep the coordinators they had as station entries
    coordinator_class: ClassVar[type[StationCoordinator]]
    # (south, west, north, east) in degrees, a loose box around the country's stations. A
    # search of every country skips one the search circle can't reach. None is always searched.
    bounds: ClassVar[tuple[float, float, float, float] | None] = None
    # Boxes like `bounds` around where the country's stations are, the mainland first. A
    # country search opens at the home location when it is inside one, and otherwise at
    # `search_start`. Empty means `bounds`. A country with far-off parts lists each.
    home_areas: ClassVar[tuple[tuple[float, float, float, float], ...]] = ()
    # (latitude, longitude) where the search opens for a home outside the country. None is
    # the middle of the first area, which suits a country whose gauges are spread evenly.
    search_start: ClassVar[tuple[float, float] | None] = None
    # How far, in metres, an empty search looks for the nearest station to suggest
    nearest_reach: ClassVar[int] = 300_000
    # A country whose data needs the user's own API key. The setup flow asks for it once,
    # checks it with `async_check_key`, and keeps it in the country entry, where a reauth
    # flow asks again if the source refuses it. `api_key_url` is where to get one.
    needs_api_key: ClassVar[bool] = False
    api_key_url: ClassVar[str] = ""
    # Whether the integration can read the country's publisher. If not, only the service can.
    reads_itself: ClassVar[bool] = True
    # Raise this by one in any change that lets the country's stations have a sensor they
    # didn't. Each station is looked up again once at the next setup, so existing stations
    # get the sensor without being removed and added again (see `async_refresh_sensors`).
    sensors_version: ClassVar[int] = 1
    # How far, in metres, from its stored position a station is looked for again
    redetect_radius: ClassVar[int] = 2000

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        # Set by `make_provider` for a country that needs a key
        self.api_key = ""

    async def async_check_key(self) -> None:
        """Make one cheap authenticated request with `api_key`.

        Raises WaterlevelAuthError if the source refuses the key, and WaterlevelError if it
        can't be reached. Only a country with `needs_api_key` implements this.
        """
        raise NotImplementedError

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

    def create_coordinator(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry[CountryRuntime],
        subentry: ConfigSubentry,
    ) -> StationCoordinator:
        cls = self.coordinator_class
        if issubclass(cls, CountryStationCoordinator):
            return cls(hass, entry, subentry, self)
        return cls(hass, entry, subentry)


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
    for name in (CONF_READ_BY, CONF_SERVICE_STATION):
        if name in fresh:
            merged[name] = fresh[name]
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
) -> None:
    """Look again for the sensors of every station added before the provider's last change.

    A station stores its sensors when it is added, so without this a new sensor would reach
    only stations added afterwards. A station that can't be looked up now is tried again at
    the next setup, and the others are not held up.
    """
    for subentry in station_subentries(entry):
        if station_source(entry, subentry) != provider.source:
            continue
        if subentry.data.get(CONF_SENSORS_VERSION, 1) >= provider.sensors_version:
            continue
        try:
            fresh = await provider.async_redetect(subentry)
        except WaterlevelError as err:
            _LOGGER.debug("Could not look again at %s station: %s", provider.source, err)
            continue
        if fresh is None:
            continue
        data = {
            **merge_sensors(subentry.data, fresh),
            CONF_SENSORS_VERSION: provider.sensors_version,
        }
        hass.config_entries.async_update_subentry(entry, subentry, data=data)


def auth_failed(provider: CountryProvider) -> ConfigEntryAuthFailed:
    """The error that makes Home Assistant ask the user for a new API key."""
    return ConfigEntryAuthFailed(
        translation_domain=DOMAIN,
        translation_key="auth_failed",
        translation_placeholders={"country": provider.country_name},
    )


def make_provider(
    hass: HomeAssistant, source: str, data: Mapping[str, Any] | None = None
) -> CountryProvider:
    """A country's provider, with the API key from the entry's data when it needs one."""
    provider = COUNTRY_PROVIDERS[source](hass)
    if provider.needs_api_key:
        provider.api_key = str((data or {}).get(CONF_API_KEY, ""))
    return provider


@dataclass
class CountryRuntime:
    """A loaded entry: a provider for each country and a coordinator for each station subentry."""

    providers: dict[str, CountryProvider]
    coordinators: dict[str, StationCoordinator] = field(default_factory=dict)


type CountryConfigEntry = ConfigEntry[CountryRuntime]
type AnyConfigEntry = WaterlevelConfigEntry | CountryConfigEntry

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


def station_coordinators(entry: AnyConfigEntry) -> list[tuple[str | None, StationCoordinator]]:
    """Each station of a loaded entry with its subentry id (None for a station entry).

    This is all the platforms need to know about the two kinds of entry.
    """
    runtime = entry.runtime_data
    if isinstance(runtime, CountryRuntime):
        return list(runtime.coordinators.items())
    return [(None, runtime)]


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
