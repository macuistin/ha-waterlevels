"""The sources of Water Levels, one provider per country.

A provider is a coordinator class. It reads its own API, says how its station appears as a
device, and may add its own sensors and options by overriding the hooks on
`StationCoordinator`. Everything else (platforms, entities, thresholds, stale tracking) is
shared. To add a country, subclass `StationCoordinator`, add its source key here and give
it config flow steps.
"""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN, ENTRY_VERSION, SOURCE_EA, SOURCE_OPW, SOURCE_SEPA
from .coordinator import StationCoordinator, WaterlevelCoordinator
from .ea_coordinator import EnvironmentAgencyCoordinator
from .sepa_coordinator import SepaCoordinator

# An entry with no source is OPW (Ireland), as every entry made before other countries was
PROVIDERS: dict[str, type[StationCoordinator]] = {
    SOURCE_OPW: WaterlevelCoordinator,
    SOURCE_EA: EnvironmentAgencyCoordinator,
    SOURCE_SEPA: SepaCoordinator,
}


def provider_for(source: str | None) -> type[StationCoordinator]:
    """The coordinator class for an entry's source."""
    return PROVIDERS.get(source or SOURCE_OPW, WaterlevelCoordinator)


# English names of the countries: a country entry's title, and the station lists that mix them
COUNTRY_NAMES = {SOURCE_OPW: "Ireland", SOURCE_EA: "England", SOURCE_SEPA: "Scotland"}


def country_unique_id(source: str) -> str:
    """A country entry's unique id, so each country can only be added once."""
    return f"country_{source}"


def device_key(source: str | None, station: str) -> str:
    """A station's key in unique ids and device identifiers, and its subentry's unique id."""
    return f"{provider_for(source).key_prefix}{station}"


def country_entry(hass: HomeAssistant, source: str) -> ConfigEntry | None:
    """The country's config entry, if the country has been added."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.version == ENTRY_VERSION and entry.unique_id == country_unique_id(source):
            return entry
    return None


def configured_stations(hass: HomeAssistant) -> set[str | None]:
    """The device key of every station added, in any country."""
    return {
        subentry.unique_id
        for entry in hass.config_entries.async_entries(DOMAIN)
        for subentry in entry.subentries.values()
    }
