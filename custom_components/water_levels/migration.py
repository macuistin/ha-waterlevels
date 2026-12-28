"""Move the stations of older versions into the one shared entry.

At first every station was its own config entry, then every country was one with its stations as
subentries, then one entry held the subentries of every country. Now that entry keeps its stations
in its own data (`stations.py`), so each is one device on the integration's page. Each step of
the way still runs, one after the other, so an installation of any earlier version arrives. A
move keeps every device, entity, unique id and entity id: only what they belong to changes.
"""

from __future__ import annotations

import inspect
import logging
from types import MappingProxyType
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er, issue_registry as ir

from .const import (
    CONF_ALERT_STAGE,
    CONF_ENTRY_KIND,
    CONF_KEPT_OPTIONS,
    CONF_SCAN_INTERVAL,
    CONF_SOURCE,
    CONF_STALE_HOURS,
    CONF_STATION,
    DEFAULT_ALERT_STAGE,
    DOMAIN,
    ENTRY_KIND_COUNTRY,
    ENTRY_KIND_SHARED,
    SHARED_ENTRY_TITLE,
    SHARED_ENTRY_UNIQUE_ID,
    SOURCE_OPW,
    SUBENTRY_STATION,
)
from .country import (
    COUNTRY_PROVIDERS,
    country_device_key,
    holds_stations,
    is_country_entry,
    is_shared_entry,
)
from .search import station_unique_id
from .stations import Station, async_add_stations, stations_of

_LOGGER = logging.getLogger(__name__)
# Newer Home Assistant releases move a device with one argument, and warn about the older two
_MOVES_DEVICES = (
    "new_config_subentry_id" in inspect.signature(dr.DeviceRegistry.async_update_device).parameters
)


def station_subentries(entry: ConfigEntry[Any]) -> list[ConfigSubentry]:
    """The stations an entry of an earlier version holds as subentries."""
    return [sub for sub in entry.subentries.values() if sub.subentry_type == SUBENTRY_STATION]


def _move_registry_entries(
    hass: HomeAssistant, old: ConfigEntry[Any], country: ConfigEntry[Any], subentry_id: str
) -> None:
    """Hand the station's entities and device to the country entry and the station's subentry."""
    entity_registry = er.async_get(hass)
    device_registry = dr.async_get(hass)
    for entity in er.async_entries_for_config_entry(entity_registry, old.entry_id):
        entity_registry.async_update_entity(
            entity.entity_id, config_entry_id=country.entry_id, config_subentry_id=subentry_id
        )
    for device in dr.async_entries_for_config_entry(device_registry, old.entry_id):
        device_registry.async_update_device(
            device.id, add_config_entry_id=country.entry_id, add_config_subentry_id=subentry_id
        )
        # The device was on the entry itself (no subentry): drop that link, keep the new one
        device_registry.async_update_device(
            device.id, remove_config_entry_id=old.entry_id, remove_config_subentry_id=None
        )


def _merged_options(country: ConfigEntry[Any], station: ConfigEntry[Any]) -> dict[str, Any]:
    """The country's options after a station joins it.

    Options are now the country's. The first station's become the country's, and the
    shortest update interval of any station wins, so no station updates less often.
    """
    options = {**station.options, **country.options}
    intervals = [
        entry.options[CONF_SCAN_INTERVAL]
        for entry in (country, station)
        if CONF_SCAN_INTERVAL in entry.options
    ]
    if intervals:
        options[CONF_SCAN_INTERVAL] = min(intervals)
    return options


async def _async_migrate(hass: HomeAssistant, old: ConfigEntry[Any]) -> None:
    source: str = old.data.get(CONF_SOURCE) or SOURCE_OPW
    # Read everything the move needs first, so an entry that can't be moved is left untouched
    provider = COUNTRY_PROVIDERS[source]
    subentry = ConfigSubentry(
        data=MappingProxyType(dict(old.data)),
        subentry_type=SUBENTRY_STATION,
        title=old.title,
        unique_id=station_unique_id(source, old.data[CONF_STATION]),
    )
    country = hass.config_entries.async_entry_for_domain_unique_id(
        DOMAIN, country_device_key(source)
    )
    if country is None:
        # The first station of a country: its entry becomes the country's
        hass.config_entries.async_update_entry(
            old,
            unique_id=country_device_key(source),
            title=provider.country_name,
            data={CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY, CONF_SOURCE: source},
        )
        country = old
    else:
        hass.config_entries.async_update_entry(country, options=_merged_options(country, old))
    hass.config_entries.async_add_subentry(country, subentry)
    _move_registry_entries(hass, old, country, subentry.subentry_id)
    if country is not old:
        await hass.config_entries.async_remove(old.entry_id)


def _kept_options(shared: ConfigEntry[Any], country: ConfigEntry[Any]) -> dict[str, Any]:
    """The country's options that differ from the shared entry's, so its stations stay as set.

    An option the country never set counts as its default where the shared entry has one set.
    """
    reader = COUNTRY_PROVIDERS[country.data[CONF_SOURCE]].coordinator_class
    defaults = {
        CONF_SCAN_INTERVAL: reader.default_scan_interval,
        CONF_STALE_HOURS: reader.default_stale_hours,
        CONF_ALERT_STAGE: DEFAULT_ALERT_STAGE,
    }
    was = {
        name: country.options.get(name, default)
        for name, default in defaults.items()
        if name in country.options or name in shared.options
    }
    return {name: value for name, value in was.items() if value != shared.options.get(name)}


def _shared_station(country: ConfigEntry[Any], subentry: ConfigSubentry) -> dict[str, Any]:
    """What a station stores in the shared entry: what it had, and its country."""
    return {**subentry.data, CONF_SOURCE: country.data[CONF_SOURCE]}


def _become_shared(hass: HomeAssistant, country: ConfigEntry[Any]) -> None:
    """Turn the first country's entry into the shared one, with its options and stations."""
    for subentry in station_subentries(country):
        hass.config_entries.async_update_subentry(
            country, subentry, data=_shared_station(country, subentry)
        )
    hass.config_entries.async_update_entry(
        country,
        unique_id=SHARED_ENTRY_UNIQUE_ID,
        title=SHARED_ENTRY_TITLE,
        data={CONF_ENTRY_KIND: ENTRY_KIND_SHARED},
    )


async def _join_shared(
    hass: HomeAssistant, shared: ConfigEntry[Any], country: ConfigEntry[Any]
) -> None:
    """Hand a country's stations to the shared entry, then remove the country's."""
    kept = _kept_options(shared, country)
    held = {subentry.unique_id for subentry in station_subentries(shared)}
    held |= {station.unique_id for station in stations_of(shared)}
    for subentry in station_subentries(country):
        if subentry.unique_id in held:
            continue
        data = _shared_station(country, subentry) | ({CONF_KEPT_OPTIONS: kept} if kept else {})
        hass.config_entries.async_add_subentry(
            shared,
            ConfigSubentry(
                data=MappingProxyType(data),
                subentry_type=SUBENTRY_STATION,
                title=subentry.title,
                unique_id=subentry.unique_id,
                subentry_id=subentry.subentry_id,
            ),
        )
    _move_country_registry(hass, country, shared)
    await hass.config_entries.async_remove(country.entry_id)


def _subentry_of(device: dr.DeviceEntry, entry: ConfigEntry[Any]) -> str | None:
    """The subentry a device belongs to, None for a country's own device.

    Newer Home Assistant releases give a device one subentry, and raise on the older mapping.
    """
    if hasattr(device, "config_subentry_id"):
        subentry_id: str | None = device.config_subentry_id
        return subentry_id
    return next(iter(device.config_entries_subentries[entry.entry_id]), None)


def _move_country_registry(
    hass: HomeAssistant, country: ConfigEntry[Any], shared: ConfigEntry[Any]
) -> None:
    """Hand the entities and devices of a country to the shared entry, in the same subentries."""
    entity_registry = er.async_get(hass)
    device_registry = dr.async_get(hass)
    for entity in er.async_entries_for_config_entry(entity_registry, country.entry_id):
        entity_registry.async_update_entity(
            entity.entity_id,
            config_entry_id=shared.entry_id,
            config_subentry_id=entity.config_subentry_id,
        )
    for device in dr.async_entries_for_config_entry(device_registry, country.entry_id):
        subentry_id = _subentry_of(device, country)
        device_registry.async_update_device(
            device.id,
            add_config_entry_id=shared.entry_id,
            add_config_subentry_id=subentry_id,
        )
        device_registry.async_update_device(
            device.id,
            remove_config_entry_id=country.entry_id,
            remove_config_subentry_id=subentry_id,
        )


async def _async_share_countries(hass: HomeAssistant) -> None:
    """Move every country's stations into the shared entry.

    An API key that a country's entry held is dropped with it: nothing asks for one any more.
    """
    for country in hass.config_entries.async_entries(DOMAIN):
        if not is_country_entry(country):
            continue
        if country.data[CONF_SOURCE] not in COUNTRY_PROVIDERS:
            continue
        try:
            await _async_share(hass, country)
        except Exception:
            # The country keeps working as its own entry, and the next start tries again
            _LOGGER.exception("Could not move the stations of %s together", country.title)


async def _async_share(hass: HomeAssistant, country: ConfigEntry[Any]) -> None:
    shared = hass.config_entries.async_entry_for_domain_unique_id(DOMAIN, SHARED_ENTRY_UNIQUE_ID)
    if shared is None:
        _become_shared(hass, country)
    else:
        await _join_shared(hass, shared, country)


def _free_registry_entries(hass: HomeAssistant, entry: ConfigEntry[Any], subentry_id: str) -> None:
    """Hand a subentry's device and entities to the entry itself, so they outlive the subentry."""
    entity_registry = er.async_get(hass)
    device_registry = dr.async_get(hass)
    for entity in er.async_entries_for_config_entry(entity_registry, entry.entry_id):
        if entity.config_subentry_id == subentry_id:
            entity_registry.async_update_entity(entity.entity_id, config_subentry_id=None)
    for device in dr.async_entries_for_config_entry(device_registry, entry.entry_id):
        if _subentry_of(device, entry) != subentry_id:
            continue
        if _MOVES_DEVICES:
            device_registry.async_update_device(device.id, new_config_subentry_id=None)
            continue
        device_registry.async_update_device(  # pragma: no cover - older Home Assistant
            device.id, add_config_entry_id=entry.entry_id, add_config_subentry_id=None
        )
        device_registry.async_update_device(  # pragma: no cover - older Home Assistant
            device.id, remove_config_entry_id=entry.entry_id, remove_config_subentry_id=subentry_id
        )


def _async_keep_in_data(hass: HomeAssistant, shared: ConfigEntry[Any]) -> None:
    """Move the shared entry's station subentries into its data, each with the id it had."""
    held = {station.unique_id for station in stations_of(shared)}
    for subentry in station_subentries(shared):
        if subentry.unique_id not in held:
            station = Station(
                subentry.title, subentry.unique_id, dict(subentry.data), subentry.subentry_id
            )
            async_add_stations(hass, shared, [station])
            _free_registry_entries(hass, shared, subentry.subentry_id)
        # Removing a subentry removes what still belongs to it, which is nothing by now
        hass.config_entries.async_remove_subentry(shared, subentry.subentry_id)


def _async_flatten(hass: HomeAssistant) -> None:
    """Stop keeping stations as subentries, which the integration's page lists above each device."""
    for shared in hass.config_entries.async_entries(DOMAIN):
        if not is_shared_entry(shared):
            continue
        try:
            _async_keep_in_data(hass, shared)
        except Exception:
            # The stations left as subentries are not read, and the next start tries again
            _LOGGER.exception("Could not move the stations of %s out of subentries", shared.title)


async def async_migrate_entries(hass: HomeAssistant) -> None:
    """Move every station into the shared entry's data. Safe to run again."""
    await _async_migrate_station_entries(hass)
    await _async_share_countries(hass)
    _async_flatten(hass)


async def _async_migrate_station_entries(hass: HomeAssistant) -> None:
    """Move every station entry under its country's entry."""
    for old in hass.config_entries.async_entries(DOMAIN):
        if holds_stations(old):
            continue
        issue_id = f"migration_failed_{old.entry_id}"
        try:
            await _async_migrate(hass, old)
        except Exception:
            # The station can't be read as its own entry, and the repair says how to get it back
            _LOGGER.exception("Could not move the station %s under its country", old.title)
            ir.async_create_issue(
                hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="migration_failed",
                translation_placeholders={"station": old.title},
            )
        else:
            ir.async_delete_issue(hass, DOMAIN, issue_id)
