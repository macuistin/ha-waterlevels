"""Move one-station config entries under their country's entry.

Before country entries every Irish, English and Scottish station was its own config
entry. Now a config entry is a country and each station is a subentry of it. The move
keeps every device, entity, unique id and entity id: only the entry and subentry they
belong to change.
"""

from __future__ import annotations

import logging
from types import MappingProxyType
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er, issue_registry as ir

from .const import (
    CONF_ENTRY_KIND,
    CONF_SCAN_INTERVAL,
    CONF_SOURCE,
    CONF_STATION,
    DOMAIN,
    ENTRY_KIND_COUNTRY,
    SOURCE_OPW,
    SUBENTRY_STATION,
)
from .country import COUNTRY_PROVIDERS, country_device_key, is_country_entry
from .search import station_unique_id

_LOGGER = logging.getLogger(__name__)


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


async def async_migrate_station_entries(hass: HomeAssistant) -> None:
    """Move every station entry under its country's entry. Safe to run again."""
    for old in hass.config_entries.async_entries(DOMAIN):
        if is_country_entry(old):
            continue
        issue_id = f"migration_failed_{old.entry_id}"
        try:
            await _async_migrate(hass, old)
        except Exception:
            # The station keeps working as its own entry, and the repair says how to move it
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
