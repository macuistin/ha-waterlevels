"""Helpers shared by the tests."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from custom_components.water_levels.const import DOMAIN
from custom_components.water_levels.coordinator import StationCoordinator
from custom_components.water_levels.stations import Station, stations_of


def station(entry: ConfigEntry[Any], index: int = 0) -> Station:
    """One of an entry's stations, the first by default."""
    return stations_of(entry)[index]


def coordinator(entry: ConfigEntry[Any], index: int = 0) -> StationCoordinator:
    """The coordinator of one of a loaded country entry's stations, the first by default."""
    return list(entry.runtime_data.coordinators.values())[index]


def device(hass: HomeAssistant, key: str) -> dr.DeviceEntry | None:
    """The device with a key, a station's or a country's.

    Through each entry's devices: the registry's lookup by identifier and its mapping are
    both deprecated in newer Home Assistant releases.
    """
    registry = dr.async_get(hass)
    for entry in hass.config_entries.async_entries(DOMAIN):
        for found in dr.async_entries_for_config_entry(registry, entry.entry_id):
            if (DOMAIN, key) in found.identifiers:
                return found
    return None


def device_owner(found: dr.DeviceEntry) -> dict[str, set[str | None]]:
    """The entry and subentries a device belongs to.

    Newer Home Assistant releases give a device one entry and one subentry, and raise on
    the older mapping.
    """
    if hasattr(found, "config_subentry_id"):
        return {found.config_entry_id: {found.config_subentry_id}}
    return found.config_entries_subentries


def station_ids(entry: ConfigEntry[Any]) -> list[str]:
    """The ids of an entry's stations, in the order they were added."""
    return [each.station_id for each in stations_of(entry)]
