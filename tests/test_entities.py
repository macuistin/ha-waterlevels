"""Tests for the station's entities, availability and diagnostics."""

from __future__ import annotations

from datetime import datetime, timedelta
from http import HTTPStatus

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import MATCH_ALL, STATE_UNAVAILABLE, STATE_UNKNOWN, EntityCategory
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    mock_restore_cache_with_extra_data,
)

from custom_components.water_levels.const import DOMAIN
from custom_components.water_levels.diagnostics import async_get_config_entry_diagnostics

from .common import coordinator as station_coordinator
from .fake_service import FakeService
from .service_stations import graiguenamanagh, set_up, shared_entry

STATION = "14029"
MEASUREMENTS = {
    "0001": "level",
    "0002": "waterTemperature",
    "0003": "gaugeBattery",
    "0014": "signalStrength",
}


def _mock_readings(
    service: FakeService, level: float = 1.42, time: str = "2026-10-19T18:00:00+00:00"
) -> None:
    """The service has a reading of everything the station measures."""
    service.statuses.clear()
    readings = {
        "level": level,
        "waterTemperature": 11.5,
        "gaugeBattery": 12.9,
        "signalStrength": -71,
    }
    for measurement, value in readings.items():
        service.series("opw", STATION, measurement, value, until=datetime.fromisoformat(time))


def _mock_outage(service: FakeService) -> None:
    service.statuses.update(dict.fromkeys(service.documents, HTTPStatus.SERVICE_UNAVAILABLE))


async def _setup(hass: HomeAssistant) -> MockConfigEntry:
    data = graiguenamanagh(
        available_sensors=[*MEASUREMENTS, "0001_daily_mean"], measurements=MEASUREMENTS
    )
    entry = shared_entry(hass, data)
    await set_up(hass, entry)
    return entry


async def test_entities_and_names(
    hass: HomeAssistant, service: FakeService, entity_registry: er.EntityRegistry
) -> None:
    _mock_readings(service)
    await _setup(hass)

    # Names come from strings.json and match the names used before translations,
    # so new installs get the same entity ids as before
    for entity_id in (
        "sensor.graiguenamanagh_water_level",
        "sensor.graiguenamanagh_daily_mean_water_level",
        "sensor.graiguenamanagh_flood_stage",
        "binary_sensor.graiguenamanagh_flood_alert",
        "number.graiguenamanagh_watch_level",
        "number.graiguenamanagh_alert_level",
        "number.graiguenamanagh_serious_level",
    ):
        assert hass.states.get(entity_id) is not None, entity_id

    level = hass.states.get("sensor.graiguenamanagh_water_level")
    assert level.state == "1.42"
    assert level.attributes["device_class"] == "distance"
    assert level.attributes["unit_of_measurement"] == "m"
    assert level.attributes["latitude"] == 52.54
    # The cards draw the river of this country
    assert level.attributes["source"] == "opw"
    assert level.attributes["country_code"] == "IE"

    stage = hass.states.get("sensor.graiguenamanagh_flood_stage")
    assert stage.state == "normal"
    assert stage.attributes["options"] == ["normal", "watch", "alert", "serious"]
    assert stage.attributes["watch_level_m"] == 1.5
    assert hass.states.get("binary_sensor.graiguenamanagh_flood_alert").state == "off"

    # Diagnostic gauge readings are kept but off by default
    for unique_suffix in ("0003", "0014"):
        entity_id = entity_registry.async_get_entity_id(
            "sensor", DOMAIN, f"{DOMAIN}_14029_{unique_suffix}"
        )
        reg = entity_registry.async_get(entity_id)
        assert reg.entity_category is EntityCategory.DIAGNOSTIC
        assert reg.disabled_by is er.RegistryEntryDisabler.INTEGRATION

    # Temperature is the gauge housing's, so it's off by default but not diagnostic
    temperature = entity_registry.async_get("sensor.graiguenamanagh_temperature")
    assert temperature.entity_category is None
    assert temperature.disabled_by is er.RegistryEntryDisabler.INTEGRATION

    watch = entity_registry.async_get("number.graiguenamanagh_watch_level")
    assert watch.entity_category is EntityCategory.CONFIG
    assert watch.unique_id == f"{DOMAIN}_14029_watch_threshold"


async def test_threshold_change_needs_no_request(hass: HomeAssistant, service: FakeService) -> None:
    _mock_readings(service, level=2.60)
    await _setup(hass)
    assert hass.states.get("sensor.graiguenamanagh_flood_stage").state == "alert"
    batches = len(service.rounds)

    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": "number.graiguenamanagh_serious_level", "value": 2.5},
        blocking=True,
    )
    assert hass.states.get("number.graiguenamanagh_serious_level").state == "2.5"
    assert hass.states.get("sensor.graiguenamanagh_flood_stage").state == "serious"
    assert hass.states.get("binary_sensor.graiguenamanagh_flood_alert").state == "on"
    assert len(service.rounds) == batches


async def test_low_water_has_no_level_until_one_is_set(
    hass: HomeAssistant,
    service: FakeService,
    entity_registry: er.EntityRegistry,
) -> None:
    """Ireland publishes no low level, so Low Water is unknown and the flood stage unchanged."""
    _mock_readings(service, level=1.42)
    await _setup(hass)
    assert hass.states.get("number.graiguenamanagh_low_water_level").state == STATE_UNKNOWN
    assert hass.states.get("binary_sensor.graiguenamanagh_low_water").state == STATE_UNKNOWN
    assert hass.states.get("sensor.graiguenamanagh_flood_stage").state == "normal"
    assert hass.states.get("binary_sensor.graiguenamanagh_flood_alert").state == "off"
    number = entity_registry.async_get("number.graiguenamanagh_low_water_level")
    assert number.entity_category is EntityCategory.CONFIG
    assert number.unique_id == f"{DOMAIN}_14029_low_water_threshold"
    binary = entity_registry.async_get("binary_sensor.graiguenamanagh_low_water")
    assert binary.unique_id == f"{DOMAIN}_14029_low_water"


async def test_low_water_follows_the_level_number(
    hass: HomeAssistant, service: FakeService
) -> None:
    _mock_readings(service, level=1.42)
    await _setup(hass)
    batches = len(service.rounds)
    for low, expected in ((1.0, "off"), (1.42, "on"), (2.0, "on")):
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": "number.graiguenamanagh_low_water_level", "value": low},
            blocking=True,
        )
        assert hass.states.get("binary_sensor.graiguenamanagh_low_water").state == expected
    # Low water is not a flood stage: the stage and Flood Alert don't move
    assert hass.states.get("sensor.graiguenamanagh_flood_stage").state == "normal"
    assert hass.states.get("binary_sensor.graiguenamanagh_flood_alert").state == "off"
    assert len(service.rounds) == batches


async def test_low_water_level_restored_after_restart(
    hass: HomeAssistant, service: FakeService
) -> None:
    mock_restore_cache_with_extra_data(
        hass,
        [
            (
                State("number.graiguenamanagh_low_water_level", "1.5"),
                {
                    "native_value": 1.5,
                    "native_min_value": 0.0,
                    "native_max_value": 15.0,
                    "native_step": 0.01,
                    "native_unit_of_measurement": "m",
                },
            )
        ],
    )
    _mock_readings(service, level=1.42)
    await _setup(hass)
    assert hass.states.get("number.graiguenamanagh_low_water_level").state == "1.5"
    assert hass.states.get("binary_sensor.graiguenamanagh_low_water").state == "on"


async def test_short_outage_keeps_last_readings(hass: HomeAssistant, service: FakeService) -> None:
    _mock_readings(service)
    entry = await _setup(hass)

    _mock_outage(service)
    await station_coordinator(entry).async_refresh()
    await hass.async_block_till_done()

    # Within the stale limit the last good readings stay, with their own timestamps
    level = hass.states.get("sensor.graiguenamanagh_water_level")
    assert level.state == "1.42"
    assert level.attributes["last_reported"] == "2026-10-19T18:00:00+00:00"
    assert hass.states.get("sensor.graiguenamanagh_flood_stage").state == "normal"
    assert hass.states.get("binary_sensor.graiguenamanagh_data_stale").state == "off"


async def test_a_reading_that_changes_nothing_writes_only_what_it_changes(
    hass: HomeAssistant, service: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    """Each write is a row in the recorder's database, for a changed attribute as for a state."""
    _mock_readings(service)
    entry = await _setup(hass)
    quiet = (
        "sensor.graiguenamanagh_flood_stage",
        "sensor.graiguenamanagh_station_information",
        "binary_sensor.graiguenamanagh_flood_alert",
        "binary_sensor.graiguenamanagh_low_water",
        "binary_sensor.graiguenamanagh_data_stale",
    )
    level = hass.states.get("sensor.graiguenamanagh_water_level")
    before = {entity_id: hass.states.get(entity_id).last_updated for entity_id in quiet}

    _mock_readings(service, time="2026-10-19T18:30:00+00:00")
    frozen_now.tick(timedelta(minutes=15))
    await station_coordinator(entry).async_refresh()
    await hass.async_block_till_done()

    assert {entity_id: hass.states.get(entity_id).last_updated for entity_id in quiet} == before
    newer = hass.states.get("sensor.graiguenamanagh_water_level")
    assert newer.state == level.state
    assert newer.attributes["last_reported"] == "2026-10-19T18:30:00+00:00"


async def test_attributes_stay_out_of_the_recorder(
    hass: HomeAssistant, service: FakeService
) -> None:
    _mock_readings(service)
    await _setup(hass)

    for state in hass.states.async_all(("sensor", "binary_sensor", "number")):
        assert MATCH_ALL in state.state_info["unrecorded_attributes"], state.entity_id


async def test_long_outage_keeps_last_values_and_flags_them_stale(
    hass: HomeAssistant, service: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    _mock_readings(service)
    entry = await _setup(hass)
    assert hass.states.get("sensor.graiguenamanagh_water_level").attributes["stale"] is False

    _mock_outage(service)
    frozen_now.tick(timedelta(hours=4))
    await station_coordinator(entry).async_refresh()
    await hass.async_block_till_done()

    # The last known values stay, with when they were taken and that they are old
    level = hass.states.get("sensor.graiguenamanagh_water_level")
    assert level.state == "1.42"
    assert level.attributes["last_reported"] == "2026-10-19T18:00:00+00:00"
    assert level.attributes["stale"] is True
    for entity_id in (
        "sensor.graiguenamanagh_flood_stage",
        "binary_sensor.graiguenamanagh_flood_alert",
    ):
        state = hass.states.get(entity_id)
        assert state.state != STATE_UNAVAILABLE, entity_id
        assert state.attributes["stale"] is True
    assert hass.states.get("number.graiguenamanagh_watch_level").state == "1.5"
    # The freshness entities say how old it is
    assert hass.states.get("binary_sensor.graiguenamanagh_data_stale").state == "on"
    assert hass.states.get("sensor.graiguenamanagh_data_age").state == "270"
    assert hass.states.get("sensor.graiguenamanagh_last_reading").state == (
        "2026-10-19T18:00:00+00:00"
    )

    _mock_readings(service, time="2026-10-19T22:15:00+00:00")
    frozen_now.tick(timedelta(minutes=15))
    await station_coordinator(entry).async_refresh()
    await hass.async_block_till_done()
    level = hass.states.get("sensor.graiguenamanagh_water_level")
    assert level.state == "1.42"
    assert level.attributes["stale"] is False
    assert hass.states.get("binary_sensor.graiguenamanagh_data_stale").state == "off"


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_missing_level_makes_flood_stage_unknown(
    hass: HomeAssistant, service: FakeService
) -> None:
    _mock_readings(service)
    del service.documents[f"/v2/sources/opw/stations/{STATION}/series?sensor=level"]
    await _setup(hass)

    assert hass.states.get("sensor.graiguenamanagh_temperature").state == "11.5"
    assert hass.states.get("sensor.graiguenamanagh_water_level").state == STATE_UNKNOWN
    assert hass.states.get("sensor.graiguenamanagh_flood_stage").state == STATE_UNKNOWN
    assert hass.states.get("binary_sensor.graiguenamanagh_flood_alert").state == STATE_UNKNOWN


async def test_setup_retries_when_station_unreachable(
    hass: HomeAssistant, service: FakeService
) -> None:
    _mock_outage(service)
    entry = await _setup(hass)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_thresholds_restored_after_restart(hass: HomeAssistant, service: FakeService) -> None:
    mock_restore_cache_with_extra_data(
        hass,
        [
            (
                State("number.graiguenamanagh_watch_level", "1.0"),
                {
                    "native_value": 1.0,
                    "native_min_value": 0.0,
                    "native_max_value": 15.0,
                    "native_step": 0.01,
                    "native_unit_of_measurement": "m",
                },
            )
        ],
    )
    _mock_readings(service, level=1.2)
    await _setup(hass)
    assert hass.states.get("number.graiguenamanagh_watch_level").state == "1.0"
    assert hass.states.get("sensor.graiguenamanagh_flood_stage").state == "watch"


async def test_diagnostics(hass: HomeAssistant, service: FakeService) -> None:
    _mock_readings(service)
    entry = await _setup(hass)

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert set(diagnostics["entry"]["data"]) == {"entry_kind", "held_stations", "kept_stations"}
    diag = diagnostics["stations"][STATION]
    assert diag["coordinator"]["last_update_success"] is True
    assert diag["coordinator"]["update_interval_seconds"] == 900
    assert diag["data"]["0001"] == 1.42
    assert diag["thresholds"] == {"watch": 1.5, "alert": 2.5, "serious": 3.5}
    assert diag["flood_stage"] == "normal"


async def test_unload(hass: HomeAssistant, service: FakeService) -> None:
    _mock_readings(service)
    entry = await _setup(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_station_without_water_level(hass: HomeAssistant, service: FakeService) -> None:
    """A temperature-only station gets no flood entities, and no coordinates when unknown."""
    service.series("opw", STATION, "waterTemperature", 9.5)
    data = graiguenamanagh(
        available_sensors=["0002"],
        measurements={"0002": "waterTemperature"},
        latitude=None,
        longitude=None,
    )
    await set_up(hass, shared_entry(hass, data))

    temperature = hass.states.get("sensor.graiguenamanagh_temperature")
    assert temperature.state == "9.5"
    assert "latitude" not in temperature.attributes
    # Data Stale applies to every station; Flood Alert needs a water level
    assert hass.states.async_entity_ids("binary_sensor") == [
        "binary_sensor.graiguenamanagh_data_stale"
    ]
    assert hass.states.async_entity_ids("number") == []
    assert hass.states.get("sensor.graiguenamanagh_flood_stage") is None


async def test_wind_direction_is_averaged_as_an_angle(
    hass: HomeAssistant, service: FakeService, entity_registry_enabled_by_default: None
) -> None:
    service.series("opw", STATION, "level", 1.42)
    service.series("opw", STATION, "windDirection", 350)
    data = graiguenamanagh(
        available_sensors=["0001", "wind_bearing"],
        measurements={"0001": "level", "wind_bearing": "windDirection"},
    )
    await set_up(hass, shared_entry(hass, data))
    wind = hass.states.get("sensor.graiguenamanagh_wind_direction")
    assert wind.attributes["device_class"] == "wind_direction"
    # Home Assistant releases without such an average keep none
    assert wind.attributes.get("state_class") in ("measurement_angle", None)


async def test_backup_and_salinity_sensors(
    hass: HomeAssistant, service: FakeService, entity_registry: er.EntityRegistry
) -> None:
    measured = {
        "0001": "level",
        "0012": "backupTemperature",
        "0013": "backupBattery",
        "0015": "salinity",
    }
    for measurement, value in zip(measured.values(), (1.42, 9.4, 13.1, 28.1), strict=True):
        service.series("opw", STATION, measurement, value)
    data = graiguenamanagh(available_sensors=[*measured], measurements=measured)
    entry = shared_entry(hass, data)
    await set_up(hass, entry)

    # Salinity is on by default; the back-up gauge's readings are not
    assert hass.states.get("sensor.graiguenamanagh_salinity").state == "28.1"
    assert station_coordinator(entry).data["0012"] == 9.4
    assert station_coordinator(entry).data["0013"] == 13.1
    for key, category in (("0012", None), ("0013", EntityCategory.DIAGNOSTIC)):
        entity_id = entity_registry.async_get_entity_id("sensor", DOMAIN, f"{DOMAIN}_14029_{key}")
        reg = entity_registry.async_get(entity_id)
        assert reg.disabled_by is er.RegistryEntryDisabler.INTEGRATION
        assert reg.entity_category is category
