"""Water Levels: real-time river gauge data for Ireland, England and Scotland."""

from __future__ import annotations

import asyncio
from functools import partial
from typing import Any

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import (
    CONF_ALERT_STAGE,
    CONF_AVAILABLE_SENSORS,
    CONF_SOURCE,
    CONF_STALE_HOURS,
    DOMAIN,
)
from .coordinator import CountryRuntime, StationCoordinator, WaterlevelConfigEntry
from .issues import async_delete_station_issue, async_update_station_issue
from .migration import async_migrate_station_entries
from .providers import provider_for

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.NUMBER]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Move one-station entries from before version 2 into their country's entry."""
    await async_migrate_station_entries(hass)
    return True


async def _async_first_refresh(coordinator: StationCoordinator) -> bool:
    """Read a station for the first time. False when nothing could be read from it at all."""
    await coordinator.async_prepare()
    try:
        await coordinator.async_config_entry_first_refresh()
    except ConfigEntryNotReady:
        # A station that has only stopped reporting still sets up, so Data Stale and
        # Last Reading can show it.
        return coordinator.last_reading_time is not None
    return True


async def async_setup_entry(hass: HomeAssistant, entry: WaterlevelConfigEntry) -> bool:
    """Set up a country: one coordinator for each of its stations."""
    provider = provider_for(entry.data.get(CONF_SOURCE))
    coordinators = {
        subentry_id: provider(hass, entry, subentry)
        for subentry_id, subentry in entry.subentries.items()
    }
    read = await asyncio.gather(*map(_async_first_refresh, coordinators.values()))
    # Retry setup only when no station can be read. One unreadable station leaves the
    # others running: its entities are unavailable until its coordinator reads it.
    if coordinators and not any(read):
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="country_unreachable",
            translation_placeholders={"country": entry.title},
        )
    entry.runtime_data = CountryRuntime(coordinators)
    for coordinator in coordinators.values():
        # A station silent for a month most likely won't come back: say so once, and
        # clear it if it does. Checked now and after every update.
        async_update_station_issue(hass, coordinator)
        entry.async_on_unload(
            coordinator.async_add_listener(partial(async_update_station_issue, hass, coordinator))
        )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # Reload for a new or removed station, or an option or sensor change, not when a
    # station's threshold suggestions are stored
    reload_key = _reload_key(entry)

    async def _async_entry_updated(hass: HomeAssistant, entry: WaterlevelConfigEntry) -> None:
        if _reload_key(entry) != reload_key:
            await hass.config_entries.async_reload(entry.entry_id)

    entry.async_on_unload(entry.add_update_listener(_async_entry_updated))
    for coordinator in coordinators.values():
        entry.async_create_background_task(
            hass, coordinator.async_load_background(), f"{DOMAIN} history {coordinator.device_key}"
        )
    return True


def _reload_key(entry: WaterlevelConfigEntry) -> tuple[dict[str, Any], tuple[Any, ...]]:
    return (
        dict(entry.options),
        tuple(
            (
                subentry_id,
                tuple(subentry.data.get(CONF_AVAILABLE_SENSORS, [])),
                subentry.data.get(CONF_STALE_HOURS),
                subentry.data.get(CONF_ALERT_STAGE),
            )
            for subentry_id, subentry in entry.subentries.items()
        ),
    )


async def async_unload_entry(hass: HomeAssistant, entry: WaterlevelConfigEntry) -> bool:
    for coordinator in entry.runtime_data.coordinators.values():
        async_delete_station_issue(hass, coordinator)
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
