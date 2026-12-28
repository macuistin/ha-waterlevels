"""Tests for the station options flow."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from .common import coordinator as station_coordinator
from .fake_service import FakeService
from .service_stations import graiguenamanagh, set_up, shared_entry


async def _setup(hass: HomeAssistant, service: FakeService) -> MockConfigEntry:
    service.series("opw", "14029", "level", 1.42)
    entry = shared_entry(hass, graiguenamanagh())
    await set_up(hass, entry)
    return entry


async def test_defaults(hass: HomeAssistant, service: FakeService) -> None:
    entry = await _setup(hass, service)
    assert station_coordinator(entry).update_interval == timedelta(minutes=15)
    assert station_coordinator(entry).stale_after == timedelta(hours=3)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    schema = result["data_schema"].schema
    defaults = {str(key): key.default() for key in schema}
    assert defaults == {
        "scan_interval": 15,
        "stale_hours": 3,
        "alert_stage": "watch",
        "redetect_sensors": False,
    }


async def test_change_interval_and_stale_limit(hass: HomeAssistant, service: FakeService) -> None:
    entry = await _setup(hass, service)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"scan_interval": 30, "stale_hours": 6}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {"scan_interval": 30, "stale_hours": 6, "alert_stage": "watch"}
    await hass.async_block_till_done()

    # The station reloaded with the new settings
    assert station_coordinator(entry).update_interval == timedelta(minutes=30)
    assert station_coordinator(entry).stale_after == timedelta(hours=6)

    # The form now shows the saved values
    result = await hass.config_entries.options.async_init(entry.entry_id)
    defaults = {str(key): key.default() for key in result["data_schema"].schema}
    assert defaults["scan_interval"] == 30
    assert defaults["stale_hours"] == 6
