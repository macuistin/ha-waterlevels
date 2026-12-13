"""Helpers shared by the tests."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentry

from custom_components.water_levels.coordinator import StationCoordinator


def station(entry: ConfigEntry[Any], index: int = 0) -> ConfigSubentry:
    """One of a country entry's station subentries, the first by default."""
    return list(entry.subentries.values())[index]


def coordinator(entry: ConfigEntry[Any], index: int = 0) -> StationCoordinator:
    """The coordinator of one of a loaded country entry's stations, the first by default."""
    return list(entry.runtime_data.coordinators.values())[index]
