"""Country entries: one config entry per country, with each station as a subentry.

A station entry (Ireland, England, Scotland and the other first sources) is one station
and its own client. A country entry is one country: it owns the client every station of
that country shares, and each station is a config subentry with its own device, linked to
the country's device. A country supplies a `CountryProvider`, and registers it in
`COUNTRY_PROVIDERS`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, ClassVar

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import UpdateFailed

from .const import (
    CONF_ENTRY_KIND,
    DOMAIN,
    ENTRY_KIND_COUNTRY,
    SUBENTRY_STATION,
    THRESHOLD_ENTITIES,
)
from .coordinator import StationCoordinator, WaterlevelConfigEntry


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

    def no_reading(self) -> UpdateFailed:
        """The error for a station nothing has ever been read from.

        Entities go unavailable and setup retries. Once there is a reading it is kept
        through any outage, and Data Stale reports its age.
        """
        return UpdateFailed(
            translation_domain=DOMAIN,
            translation_key="update_failed",
            translation_placeholders={"station": self.station, "error": "no reading available"},
        )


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
    # Who publishes the data, for the country device's manufacturer
    publisher: ClassVar[str]
    # The attribution sentence the publisher asks for, and its licence, shown when adding
    attribution: ClassVar[str]
    licence: ClassVar[str]
    coordinator_class: ClassVar[type[CountryStationCoordinator]]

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

    def create_coordinator(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry[CountryRuntime],
        subentry: ConfigSubentry,
    ) -> CountryStationCoordinator:
        return self.coordinator_class(hass, entry, subentry, self)


@dataclass
class CountryRuntime:
    """A loaded country entry: the shared provider and a coordinator per station subentry."""

    provider: CountryProvider
    coordinators: dict[str, CountryStationCoordinator] = field(default_factory=dict)


type CountryConfigEntry = ConfigEntry[CountryRuntime]
type AnyConfigEntry = WaterlevelConfigEntry | CountryConfigEntry

# The countries with a country entry, by source
COUNTRY_PROVIDERS: dict[str, type[CountryProvider]] = {}


def is_country_entry(entry: ConfigEntry[Any]) -> bool:
    """True for a country entry, false for a station entry."""
    return entry.data.get(CONF_ENTRY_KIND) == ENTRY_KIND_COUNTRY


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
) -> None:
    """Create the country's device, so its stations' devices can sit under it."""
    dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, country_device_key(provider.source))},
        entry_type=dr.DeviceEntryType.SERVICE,
        name=provider.country_name,
        manufacturer=provider.publisher,
    )
