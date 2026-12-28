"""Water Levels: real-time river gauge data for rivers in several countries."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.typing import ConfigType

from .card_resource import (
    async_add_card_resource,
    async_remove_card_resource,
    async_serve_cards,
)
from .const import CONF_AVAILABLE_SENSORS, CONF_KEPT_OPTIONS, CONF_SOURCE, DOMAIN
from .coordinator import StationCoordinator
from .country import (
    COUNTRY_PROVIDERS,
    CountryConfigEntry,
    CountryProvider,
    CountryRuntime,
    async_link_station_devices,
    async_refresh_sensors,
    async_register_country_device,
    async_remove_unused_countries,
    holds_stations,
    is_country_entry,
    make_provider,
    station_coordinators,
    station_source,
    station_subentries,
)
from .issues import (
    async_delete_station_issue,
    async_report_unlisted_station,
    async_update_station_issue,
)
from .migration import async_migrate_entries
from .providers import NAMED_PROVIDERS
from .service_api import async_get_service
from .service_catalogue import async_get_catalogue
from .service_country import ServiceCountryProvider
from .service_readings import SharedReadings

# What an entry was set up with that needs a reload when it changes
type _ReloadKey = tuple[Any, ...]

# How soon a station the service could not be asked about is looked up again
LOOK_UP_AGAIN = timedelta(minutes=10)
PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.NUMBER]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the cards, and move every station into the one shared entry."""
    await async_serve_cards(hass)
    await async_migrate_entries(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: CountryConfigEntry) -> bool:
    await async_add_card_resource(hass)
    if holds_stations(entry):
        return await _async_setup_stations(hass, entry)
    # Only a station that could not be moved under its country is still its own entry
    raise ConfigEntryError(translation_domain=DOMAIN, translation_key="station_not_moved")


async def _async_first_refresh(coordinator: StationCoordinator) -> ConfigEntryNotReady | None:
    """Read a station for the first time; return the error if it can't be read at all.

    A station that has only stopped reporting still sets up, so Data Stale and Last
    Reading can show it.
    """
    try:
        await coordinator.async_config_entry_first_refresh()
    except ConfigEntryNotReady as err:
        if coordinator.last_reading_time is None:
            return err
    return None


def _async_watch_station(
    hass: HomeAssistant, entry: ConfigEntry[Any], coordinator: StationCoordinator
) -> None:
    """Say once when a station has been silent for a month, and clear it if it reports again.

    Checked now and after every update.
    """
    async_update_station_issue(hass, coordinator)
    entry.async_on_unload(
        coordinator.async_add_listener(lambda: async_update_station_issue(hass, coordinator))
    )
    entry.async_create_background_task(
        hass, coordinator.async_load_background(), f"{DOMAIN} history {coordinator.device_key}"
    )


async def _async_know_countries(
    hass: HomeAssistant, entry: CountryConfigEntry, sources: set[str]
) -> None:
    """Learn from the service about the countries that only it can describe."""
    if not sources - NAMED_PROVIDERS.keys():
        return
    catalogue = async_get_catalogue(hass)
    await catalogue.async_load()
    if sources - COUNTRY_PROVIDERS.keys():
        await catalogue.async_refresh()
        return
    # What is stored is enough to start with. A changed credit or licence is used from next time
    entry.async_create_background_task(hass, catalogue.async_refresh(), f"{DOMAIN} countries")


async def _async_make_providers(
    hass: HomeAssistant, entry: CountryConfigEntry
) -> dict[str, CountryProvider]:
    """A provider for each country the entry has a station of, or for a country entry's own."""
    sources = {station_source(entry, subentry) for subentry in station_subentries(entry)}
    if is_country_entry(entry):
        sources.add(entry.data[CONF_SOURCE])
    await _async_know_countries(hass, entry, sources)
    if unknown := sources - COUNTRY_PROVIDERS.keys():
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="unknown_country",
            translation_placeholders={"country": ", ".join(sorted(unknown))},
        )
    providers = {source: make_provider(hass, source) for source in sorted(sources)}
    # One round of requests to the service for the stations of every country
    readings = SharedReadings(async_get_service(hass))
    for provider in providers.values():
        if isinstance(provider, ServiceCountryProvider):
            provider.readings = readings
    return providers


def _async_retry_later(hass: HomeAssistant, entry: CountryConfigEntry) -> None:
    """Set the entry up again soon, for the stations that could not be looked up now."""

    @callback
    def _async_set_up_again(_: datetime) -> None:
        hass.config_entries.async_schedule_reload(entry.entry_id)

    entry.async_on_unload(async_call_later(hass, LOOK_UP_AGAIN, _async_set_up_again))


async def _async_make_coordinators(
    hass: HomeAssistant, entry: CountryConfigEntry, runtime: CountryRuntime
) -> None:
    """A coordinator for each station that can be read. The others are reported or tried again."""
    unlisted = {
        subentry.subentry_id
        for provider in runtime.providers.values()
        for subentry in await async_refresh_sensors(hass, entry, provider)
    }
    waiting = False
    for subentry in station_subentries(entry):
        provider = runtime.providers[station_source(entry, subentry)]
        if provider.can_read(subentry):
            coordinator = provider.create_coordinator(hass, entry, subentry)
            runtime.coordinators[subentry.subentry_id] = coordinator
        elif subentry.subentry_id in unlisted:
            async_report_unlisted_station(hass, entry, subentry)
        else:
            waiting = True
    if not waiting:
        return
    if not runtime.coordinators:
        raise ConfigEntryNotReady(translation_domain=DOMAIN, translation_key="not_looked_up")
    _async_retry_later(hass, entry)


async def _async_setup_stations(hass: HomeAssistant, entry: CountryConfigEntry) -> bool:
    """Set up an entry that holds stations: a provider per country, a coordinator per station."""
    runtime = CountryRuntime(await _async_make_providers(hass, entry))
    await _async_make_coordinators(hass, entry, runtime)
    set_up_with = _reload_key(entry)
    await asyncio.gather(*(c.async_prepare() for c in runtime.coordinators.values()))
    errors = await asyncio.gather(*(_async_first_refresh(c) for c in runtime.coordinators.values()))
    # Retry setup only when no station can be read at all. A station that fails among
    # others stays unavailable and is retried on the next update.
    if runtime.coordinators and all(errors):
        raise next(err for err in errors if err is not None)
    entry.runtime_data = runtime
    countries = {
        source: async_register_country_device(hass, entry, provider)
        for source, provider in runtime.providers.items()
    }
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    async_link_station_devices(hass, entry, countries)
    async_remove_unused_countries(hass, entry, countries)
    _async_listen_for_changes(entry, set_up_with)
    for coordinator in runtime.coordinators.values():
        _async_watch_station(hass, entry, coordinator)
    return True


def _async_listen_for_changes(entry: CountryConfigEntry, set_up_with: _ReloadKey) -> None:
    """Reload for option or sensor changes, and when the entry gains or loses a station.

    Not when a station stores its threshold suggestions.
    """
    reloading = False

    async def _async_entry_updated(hass: HomeAssistant, entry: CountryConfigEntry) -> None:
        nonlocal reloading
        # One save changes several stations and then the options: let it finish, and reload once
        await asyncio.sleep(0)
        if not reloading and _reload_key(entry) != set_up_with:
            reloading = True
            await hass.config_entries.async_reload(entry.entry_id)

    entry.async_on_unload(entry.add_update_listener(_async_entry_updated))


def _reload_key(entry: ConfigEntry[Any]) -> _ReloadKey:
    # A station's sensors and options, not all its data: it also stores what it looks up about
    # itself
    return (
        dict(entry.options),
        {
            sub.subentry_id: (
                tuple(sub.data.get(CONF_AVAILABLE_SENSORS, [])),
                dict(sub.data.get(CONF_KEPT_OPTIONS, {})),
            )
            for sub in station_subentries(entry)
        },
    )


async def async_unload_entry(hass: HomeAssistant, entry: CountryConfigEntry) -> bool:
    for _, coordinator in station_coordinators(entry):
        async_delete_station_issue(hass, coordinator)
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: CountryConfigEntry) -> None:
    """Take the cards off the dashboards, and forget the service's pass, with the last entry."""
    if not hass.config_entries.async_entries(DOMAIN):
        await async_get_service(hass).async_forget_pass()
        await async_remove_card_resource(hass)
