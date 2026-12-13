"""Diagnostics for Water Levels.

Everything here is public data about gauge stations, so nothing is redacted.
"""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .const import THRESHOLD_ENTITIES
from .coordinator import StationCoordinator, WaterlevelConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: WaterlevelConfigEntry
) -> dict[str, Any]:
    """Return the country's entry and, for each station, its readings and coordinator state."""
    return {
        "entry": {
            "title": entry.title,
            "version": entry.version,
            "data": dict(entry.data),
            "options": dict(entry.options),
        },
        "stations": [
            _station(coordinator) for coordinator in entry.runtime_data.coordinators.values()
        ],
    }


def _station(coordinator: StationCoordinator) -> dict[str, Any]:
    subentry = coordinator.config_entry.subentries[coordinator.subentry.subentry_id]
    return {
        "title": subentry.title,
        "data": dict(subentry.data),
        "coordinator": {
            "last_update_success": coordinator.last_update_success,
            "last_exception": repr(coordinator.last_exception)
            if coordinator.last_exception
            else None,
            "update_interval_seconds": coordinator.update_interval.total_seconds()
            if coordinator.update_interval
            else None,
            "latitude": coordinator.latitude,
            "longitude": coordinator.longitude,
        },
        "readings": coordinator.data,
        "sensor_attributes": coordinator.sensor_attrs,
        "thresholds": {key: coordinator.get_threshold(key) for key in THRESHOLD_ENTITIES},
        "default_thresholds": coordinator.default_thresholds()[0],
        "default_thresholds_source": coordinator.default_thresholds()[1],
        "station_info": coordinator.station_info,
        "flood_stage": coordinator.flood_stage(),
    }
