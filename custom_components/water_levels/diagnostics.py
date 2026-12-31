"""Diagnostics for Water Levels.

Everything here is public data about a gauge station, except a linked account's key and a
country's API key of an earlier version, which are redacted.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant

from .const import CONF_ACCOUNT_KEY, CONF_SERVICE_STATION, THRESHOLD_ENTITIES
from .coordinator import StationCoordinator
from .country import CountryConfigEntry, station_coordinators
from .official_warning_entity import as_attribute
from .overflow_entity import as_attribute as as_overflow


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: CountryConfigEntry
) -> dict[str, Any]:
    """Return the entry, the latest readings and the coordinator's state."""
    entry_info = {
        "title": entry.title,
        "version": entry.version,
        "data": async_redact_data(entry.data, {CONF_API_KEY, CONF_ACCOUNT_KEY}),
        "options": dict(entry.options),
    }
    # One block per station, keyed by its device key
    return {
        "entry": entry_info,
        "stations": {
            coordinator.device_key: _station_diagnostics(coordinator)
            for _, coordinator in station_coordinators(entry)
        },
        "official_warnings": _official_warnings(entry),
        "sewer_overflows": _sewer_overflows(entry),
    }


def _sewer_overflows(entry: CountryConfigEntry) -> dict[str, Any]:
    """What the monitors near each station say. None is a station nobody could check."""
    if (overflows := entry.runtime_data.overflows) is None:
        return {}
    return {
        station.device_key: None
        if (told := overflows.told(station)) is None
        else {
            "running": told.running,
            "monitors": told.monitors,
            "listed": [as_overflow(overflow) for overflow in told.listed],
        }
        for station in overflows.stations
    }


def _official_warnings(entry: CountryConfigEntry) -> dict[str, Any]:
    """Who warns at each station and what is in force. None is a station nobody could check."""
    if (warnings := entry.runtime_data.official_warnings) is None:
        return {}
    return {
        station.device_key: {
            "issuer": issuer.name,
            "in_force": None
            if (in_force := warnings.in_force(station)) is None
            else [as_attribute(warning) for warning in in_force],
        }
        for station in warnings.stations
        if (issuer := warnings.issuer(station))
    }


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
        "read_by": "service" if CONF_SERVICE_STATION in coordinator.entry_data else "integration",
        "data": coordinator.data,
        "sensor_attributes": coordinator.sensor_attrs,
        "thresholds": {key: coordinator.get_threshold(key) for key in THRESHOLD_ENTITIES},
        "low_water_level": coordinator.get_low_water(),
        "default_thresholds": coordinator.default_thresholds()[0],
        "default_thresholds_source": coordinator.default_thresholds()[1],
        "station_info": coordinator.station_info,
        "flood_stage": coordinator.flood_stage(),
    }
