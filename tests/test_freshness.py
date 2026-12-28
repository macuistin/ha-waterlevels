"""Tests for keeping the last good reading and reporting how fresh the data is."""

from __future__ import annotations

from datetime import datetime, timedelta
from http import HTTPStatus

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
import pytest

from .common import coordinator as station_coordinator
from .fake_service import FakeService
from .service_stations import graiguenamanagh, set_up, shared_entry

TEMPERATURE_ONLY = {"available_sensors": ["0002"], "measurements": {"0002": "waterTemperature"}}


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_keeps_last_reading_and_its_age(
    hass: HomeAssistant, service: FakeService, freezer: FrozenDateTimeFactory
) -> None:
    service.series("opw", "14029", "level", 1.42)
    service.series("opw", "14029", "waterTemperature", 12.3)
    measured = {"0001": "level", "0002": "waterTemperature"}
    data = graiguenamanagh(available_sensors=[*measured], measurements=measured)
    entry = shared_entry(hass, data)
    await set_up(hass, entry)

    last_reading = hass.states.get("sensor.graiguenamanagh_last_reading")
    assert last_reading.state == "2026-10-19T18:15:00+00:00"
    assert hass.states.get("sensor.graiguenamanagh_data_age").state == "15"
    assert hass.states.get("binary_sensor.graiguenamanagh_data_stale").state == "off"

    # The service goes down for two hours
    service.statuses.update(dict.fromkeys(service.documents, HTTPStatus.SERVICE_UNAVAILABLE))
    freezer.tick(timedelta(hours=2))
    await station_coordinator(entry).async_refresh()
    await hass.async_block_till_done()

    level = hass.states.get("sensor.graiguenamanagh_water_level")
    assert level.state == "1.42"
    assert level.attributes["last_reported"] == "2026-10-19T18:15:00+00:00"
    assert hass.states.get("sensor.graiguenamanagh_temperature").state == "12.3"
    assert hass.states.get("sensor.graiguenamanagh_data_age").state == "135"
    assert hass.states.get("binary_sensor.graiguenamanagh_data_stale").state == "off"


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_station_with_only_old_data_sets_up_as_stale(
    hass: HomeAssistant, service: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    # A gauge that stopped reporting: its last reading is a day old
    a_day_old = datetime.fromisoformat("2026-10-18T18:00:00+00:00")
    service.series("opw", "14029", "waterTemperature", 9.0, until=a_day_old)
    entry = shared_entry(hass, graiguenamanagh(**TEMPERATURE_ONLY))
    await set_up(hass, entry)

    # It still sets up, so the freshness entities can say the gauge has gone quiet
    assert entry.state is ConfigEntryState.LOADED
    temperature = hass.states.get("sensor.graiguenamanagh_temperature")
    assert temperature.state == "9.0"
    assert temperature.attributes["stale"] is True
    assert hass.states.get("binary_sensor.graiguenamanagh_data_stale").state == "on"
    last = hass.states.get("sensor.graiguenamanagh_last_reading")
    assert last.state == "2026-10-18T18:00:00+00:00"

    # It keeps polling, and recovers when the gauge reports again
    coordinator = station_coordinator(entry)
    assert coordinator._unsub_refresh is not None
    service.series("opw", "14029", "waterTemperature", 9.5)
    frozen_now.tick(timedelta(minutes=15))
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.graiguenamanagh_temperature").state == "9.5"
    assert hass.states.get("binary_sensor.graiguenamanagh_data_stale").state == "off"
