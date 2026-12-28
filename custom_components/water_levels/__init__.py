"""Water Levels: real-time river gauge data for rivers in several countries."""

from __future__ import annotations

import asyncio
from typing import Any, cast

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .card_resource import (
    async_add_card_resource,
    async_remove_card_resource,
    async_serve_cards,
)
from .const import CONF_AVAILABLE_SENSORS, CONF_SOURCE, DOMAIN
from .coordinator import StationCoordinator, WaterlevelConfigEntry
from .country import (
    COUNTRY_PROVIDERS,
    AnyConfigEntry,
    CountryConfigEntry,
    CountryRuntime,
    async_link_station_devices,
    async_refresh_sensors,
    async_register_country_device,
    is_country_entry,
    make_provider,
    station_coordinators,
    station_subentries,
)
from .issues import async_delete_station_issue, async_update_station_issue
from .migration import async_migrate_station_entries
from .providers import provider_for

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.NUMBER]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the cards, and move stations that are still their own entry under their country."""
    await async_serve_cards(hass)
    await async_migrate_station_entries(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: AnyConfigEntry) -> bool:
    await async_add_card_resource(hass)
    if is_country_entry(entry):
        return await _async_setup_country(hass, cast(CountryConfigEntry, entry))
    # Only a station that could not be moved under its country is still its own entry
    return await _async_setup_station(hass, cast(WaterlevelConfigEntry, entry))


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


async def _async_setup_station(hass: HomeAssistant, entry: WaterlevelConfigEntry) -> bool:
    coordinator = provider_for(entry.data.get(CONF_SOURCE))(hass, entry)
    await coordinator.async_prepare()
    # Retry setup when the station can't be read at all
    if (err := await _async_first_refresh(coordinator)) is not None:
        raise err
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _async_listen_for_changes(entry)
    _async_watch_station(hass, entry, coordinator)
    return True


async def _async_setup_country(hass: HomeAssistant, entry: CountryConfigEntry) -> bool:
    """Set up a country: one shared provider and a coordinator for each station subentry."""
    source = entry.data[CONF_SOURCE]
    if source not in COUNTRY_PROVIDERS:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="unknown_country",
            translation_placeholders={"country": source},
        )
    provider = make_provider(hass, source, entry.data)
    runtime = CountryRuntime(provider)
    await async_refresh_sensors(hass, entry, provider)
    for subentry in station_subentries(entry):
        runtime.coordinators[subentry.subentry_id] = provider.create_coordinator(
            hass, entry, subentry
        )
    await asyncio.gather(*(c.async_prepare() for c in runtime.coordinators.values()))
    errors = await asyncio.gather(*(_async_first_refresh(c) for c in runtime.coordinators.values()))
    # Retry setup only when no station can be read at all. A station that fails among
    # others stays unavailable and is retried on the next update.
    if runtime.coordinators and all(errors):
        raise next(err for err in errors if err is not None)
    entry.runtime_data = runtime
    country_device = async_register_country_device(hass, entry, provider)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    async_link_station_devices(hass, entry, country_device)
    _async_listen_for_changes(entry)
    for coordinator in runtime.coordinators.values():
        _async_watch_station(hass, entry, coordinator)
    return True


def _async_listen_for_changes(entry: AnyConfigEntry) -> None:
    """Reload for option or sensor changes, and when a country gains or loses a station.

    Not when a station stores its threshold suggestions.
    """
    reload_key = _reload_key(entry)

    async def _async_entry_updated(hass: HomeAssistant, entry: AnyConfigEntry) -> None:
        if _reload_key(entry) != reload_key:
            await hass.config_entries.async_reload(entry.entry_id)

    entry.async_on_unload(entry.add_update_listener(_async_entry_updated))


def _reload_key(entry: ConfigEntry[Any]) -> tuple[Any, ...]:
    # A station's sensors, not all its data: it also stores what it looks up about itself
    return (
        dict(entry.options),
        tuple(entry.data.get(CONF_AVAILABLE_SENSORS, [])),
        {
            sub.subentry_id: tuple(sub.data.get(CONF_AVAILABLE_SENSORS, []))
            for sub in station_subentries(entry)
        },
    )


async def async_unload_entry(hass: HomeAssistant, entry: AnyConfigEntry) -> bool:
    for _, coordinator in station_coordinators(entry):
        async_delete_station_issue(hass, coordinator)
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: AnyConfigEntry) -> None:
    """Take the cards off the dashboards with the last entry."""
    if not hass.config_entries.async_entries(DOMAIN):
        await async_remove_card_resource(hass)
