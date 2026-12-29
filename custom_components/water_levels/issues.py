"""Repair issues for a station that has stopped reporting for good, or that nobody can read."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import StationCoordinator
from .repairs import CONF_ENTRY_ID, CONF_STATION_ID
from .service_api import async_get_service
from .stations import Station

# A gauge that has reported nothing for this long has most likely been decommissioned.
# Shorter outages are shown by Data Stale and Last Reading, which need no action.
DEAD_AFTER = timedelta(days=30)
SERVICE_FULL_ISSUE = "service_full"


def issue_id(coordinator: StationCoordinator) -> str:
    """The repair issue's id: one per station, so it can't be raised twice."""
    entry_id = coordinator.config_entry.entry_id
    return f"station_not_reporting_{entry_id}_{coordinator.station_id}"


@callback
def async_update_station_issue(hass: HomeAssistant, coordinator: StationCoordinator) -> None:
    """Raise the repair issue when the station's newest reading is DEAD_AFTER old, else clear it."""
    last = coordinator.last_reading_time
    if last is None or dt_util.utcnow() - last <= DEAD_AFTER:
        ir.async_delete_issue(hass, DOMAIN, issue_id(coordinator))
        return
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id(coordinator),
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="station_not_reporting",
        translation_placeholders={
            "station": coordinator.station_name,
            "days": str((dt_util.utcnow() - last).days),
        },
    )


@callback
def async_delete_station_issue(hass: HomeAssistant, coordinator: StationCoordinator) -> None:
    """Remove the issue when the station is removed or unloaded."""
    ir.async_delete_issue(hass, DOMAIN, issue_id(coordinator))


@callback
def async_report_unlisted_station(
    hass: HomeAssistant, entry: ConfigEntry[Any], station: Station
) -> None:
    """Say that the service doesn't have a station, until the entry unloads.

    Each setup looks for the station again, so the issue goes once the service has it. The
    repair itself removes the station (`repairs.py`).
    """
    unlisted_id = f"station_not_in_service_{entry.entry_id}_{station.station_id}"
    ir.async_create_issue(
        hass,
        DOMAIN,
        unlisted_id,
        data={CONF_ENTRY_ID: entry.entry_id, CONF_STATION_ID: station.station_id},
        is_fixable=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key="station_not_in_service",
        translation_placeholders={"station": station.title},
    )
    entry.async_on_unload(lambda: ir.async_delete_issue(hass, DOMAIN, unlisted_id))


@callback
def async_report_too_many_stations(
    hass: HomeAssistant, entry: ConfigEntry[Any], late: list[str], limit: int
) -> None:
    """Say which stations are read only now and then, until the entry unloads.

    Removing a station sets the entry up again, so the issue goes once there is room.
    """
    too_many_id = f"too_many_stations_{entry.entry_id}"
    ir.async_create_issue(
        hass,
        DOMAIN,
        too_many_id,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="too_many_stations",
        translation_placeholders={"limit": str(limit), "stations": "; ".join(late)},
    )
    entry.async_on_unload(lambda: ir.async_delete_issue(hass, DOMAIN, too_many_id))


@callback
def async_update_full_issue(hass: HomeAssistant) -> None:
    """Say that the service takes no more homes for as long as it refuses this one."""
    if not async_get_service(hass).is_full:
        ir.async_delete_issue(hass, DOMAIN, SERVICE_FULL_ISSUE)
        return
    ir.async_create_issue(
        hass,
        DOMAIN,
        SERVICE_FULL_ISSUE,
        is_fixable=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key=SERVICE_FULL_ISSUE,
    )
