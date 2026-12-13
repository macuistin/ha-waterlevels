"""Move one-station config entries (version 1) into country entries (version 2).

Until version 2 every station was its own config entry. Now a config entry is a country
and each station is a subentry of it. The move keeps every device, entity, unique id and
entity id: only the entry and subentry they belong to change.
"""

from __future__ import annotations

import logging
from types import MappingProxyType
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er, issue_registry as ir

from .const import (
    CONF_ALERT_STAGE,
    CONF_SCAN_INTERVAL,
    CONF_SOURCE,
    CONF_STALE_HOURS,
    CONF_STATION,
    DOMAIN,
    ENTRY_VERSION,
    SOURCE_OPW,
    SUBENTRY_STATION,
)
from .providers import COUNTRY_NAMES, PROVIDERS, country_entry, country_unique_id, device_key

_LOGGER = logging.getLogger(__name__)
# The station settings that were options of a version 1 entry and now sit in the subentry
STATION_OPTIONS = (CONF_STALE_HOURS, CONF_ALERT_STAGE)


def _move_registry_entries(
    hass: HomeAssistant, old: ConfigEntry, country: ConfigEntry, subentry_id: str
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


def _merged_options(country: ConfigEntry, old_options: dict[str, Any]) -> dict[str, Any]:
    """The country's options with a station's: the shortest update interval wins."""
    intervals = [
        options[CONF_SCAN_INTERVAL]
        for options in (country.options, old_options)
        if CONF_SCAN_INTERVAL in options
    ]
    return {CONF_SCAN_INTERVAL: min(intervals)} if intervals else {}


async def _async_migrate(hass: HomeAssistant, old: ConfigEntry) -> None:
    source: str = old.data.get(CONF_SOURCE) or SOURCE_OPW
    if source not in PROVIDERS:
        raise ValueError(f"unknown source {source}")
    old_options = dict(old.options)
    subentry = ConfigSubentry(
        data=MappingProxyType(
            {**old.data, **{key: old_options[key] for key in STATION_OPTIONS if key in old_options}}
        ),
        subentry_type=SUBENTRY_STATION,
        title=old.title,
        unique_id=device_key(source, old.data[CONF_STATION]),
    )
    country = country_entry(hass, source)
    if country is None:
        # The first station of a country: its entry becomes the country's
        hass.config_entries.async_update_entry(
            old,
            version=ENTRY_VERSION,
            unique_id=country_unique_id(source),
            title=COUNTRY_NAMES[source],
            data={CONF_SOURCE: source},
            options=_merged_options(old, {}),
        )
        hass.config_entries.async_add_subentry(old, subentry)
        _move_registry_entries(hass, old, old, subentry.subentry_id)
        return
    hass.config_entries.async_add_subentry(country, subentry)
    hass.config_entries.async_update_entry(country, options=_merged_options(country, old_options))
    _move_registry_entries(hass, old, country, subentry.subentry_id)
    await hass.config_entries.async_remove(old.entry_id)


async def async_migrate_station_entries(hass: HomeAssistant) -> None:
    """Move every version 1 entry into its country's entry. Safe to run again."""
    for old in hass.config_entries.async_entries(DOMAIN):
        if old.version >= ENTRY_VERSION:
            continue
        try:
            await _async_migrate(hass, old)
        except Exception:
            # Re-adding a station is quick, so say how rather than stop the others
            _LOGGER.exception("Could not migrate the station entry %s", old.title)
            ir.async_create_issue(
                hass,
                DOMAIN,
                f"migration_failed_{old.entry_id}",
                is_fixable=False,
                severity=ir.IssueSeverity.ERROR,
                translation_key="migration_failed",
                translation_placeholders={"station": old.title},
            )
