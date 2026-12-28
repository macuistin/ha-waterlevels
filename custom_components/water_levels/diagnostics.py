"""Diagnostics for Water Levels.

Everything here is public data about a gauge station, except a country's API key, which is
redacted.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant

from .const import CONF_READ_BY, THRESHOLD_ENTITIES
from .coordinator import StationCoordinator
from .country import AnyConfigEntry, CountryRuntime


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: AnyConfigEntry
) -> dict[str, Any]:
    """Return the entry, the latest readings and the coordinator's state."""
    entry_info = {
        "title": entry.title,
        "version": entry.version,
        "data": async_redact_data(entry.data, {CONF_API_KEY}),
        "options": dict(entry.options),
    }
    runtime = entry.runtime_data
    if isinstance(runtime, CountryRuntime):
        # One block per station, keyed by its device key
        return {
            "entry": entry_info,
            "stations": {
                coordinator.device_key: _station_diagnostics(coordinator)
                for coordinator in runtime.coordinators.values()
            },
        }
    return {"entry": entry_info, **_station_diagnostics(runtime)}


def _station_diagnostics(coordinator: StationCoordinator) -> dict[str, Any]:
    """One station's coordinator state and latest readings."""
    return {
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
        # Whether the service or the publisher is asked, for a report of a wrong reading
        "read_by": coordinator.entry_data.get(CONF_READ_BY),
        "data": coordinator.data,
        "sensor_attributes": coordinator.sensor_attrs,
        "thresholds": {key: coordinator.get_threshold(key) for key in THRESHOLD_ENTITIES},
        "low_water_level": coordinator.get_low_water(),
        "default_thresholds": coordinator.default_thresholds()[0],
        "default_thresholds_source": coordinator.default_thresholds()[1],
        "station_info": coordinator.station_info,
        "flood_stage": coordinator.flood_stage(),
    }
