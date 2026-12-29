"""Tests for flood thresholds suggested from a station's history, and the alert stage."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from http import HTTPStatus
from typing import Any

from homeassistant.core import HomeAssistant, State
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    mock_restore_cache_with_extra_data,
)

from custom_components.water_levels.api import Reading
from custom_components.water_levels.countries.united_states import flood_stage_thresholds
from custom_components.water_levels.thresholds import (
    alarm_thresholds,
    gauge_mark_thresholds,
    stage_scale_thresholds,
    suggest_thresholds,
)

from .common import coordinator as station_coordinator, station
from .fake_service import FakeService
from .flows import open_settings
from .service_stations import graiguenamanagh, set_up, shared_entry

TODAY = datetime(2026, 10, 19, tzinfo=UTC)
# 1000 days of daily levels from 0 to 2 m
HISTORY = [Reading(TODAY - timedelta(days=1000 - i), i / 500) for i in range(1001)]
DAYS_PATH = "/v2/sources/opw/stations/14029/days"
WATCH_RESTORE = (
    State("number.graiguenamanagh_watch_level", "1.2"),
    {
        "native_value": 1.2,
        "native_min_value": 0.0,
        "native_max_value": 15.0,
        "native_step": 0.01,
        "native_unit_of_measurement": "m",
    },
)


def test_suggest_thresholds() -> None:
    assert suggest_thresholds(HISTORY) == {
        "watch": 1.9,
        "alert": 1.98,
        "serious": 2.0,
        "typical": 1.0,
        "record": 2.0,
    }
    assert suggest_thresholds(HISTORY[:100]) is None
    # A flat record still gives stages in order
    flat = suggest_thresholds([Reading(reading.time, 0.5) for reading in HISTORY])
    assert flat is not None
    assert (flat["watch"], flat["alert"], flat["serious"]) == (0.5, 0.5, 0.5)


def test_alarm_thresholds() -> None:
    levels = {"p01": 1.4, "annual_max_median": 1.47, "annual_max_highest": 2.52, "p05": 1.0}
    assert alarm_thresholds(levels) == {"watch": 1.4, "alert": 1.47, "serious": 2.52}
    # Out-of-order levels are put in order
    assert alarm_thresholds({"p01": 2.0, "annual_max_median": 1.0, "annual_max_highest": 1.5}) == {
        "watch": 2.0,
        "alert": 2.0,
        "serious": 2.0,
    }
    # A station missing any of the three gets none
    assert alarm_thresholds({"p01": 1.4, "annual_max_median": 1.47}) is None
    assert alarm_thresholds({}) is None


def test_stage_scale_thresholds() -> None:
    assert stage_scale_thresholds({"typical_high": 5.0, "highest_recent": 6.0}) == {
        "watch": 5.5,
        "alert": 5.8,
        "serious": 6.0,
    }
    assert stage_scale_thresholds({"typical_high": 5.0}) is None
    assert stage_scale_thresholds({"typical_high": 5.0, "highest_recent": 5.0}) is None
    assert stage_scale_thresholds({}) is None


def test_gauge_marks_set_the_thresholds() -> None:
    assert gauge_mark_thresholds({"m_i": 6.2, "m_ii": 8.3}) == {
        "watch": 6.2,
        "alert": 7.25,
        "serious": 8.3,
    }
    # The highest navigable level stands in for Marke II, and the higher of the two is used
    assert gauge_mark_thresholds({"m_i": 3.0, "hsw": 5.0}) == {
        "watch": 3.0,
        "alert": 4.0,
        "serious": 5.0,
    }
    assert gauge_mark_thresholds({"m_i": 3.0, "m_ii": 4.0, "hsw": 5.0})["serious"] == 5.0


@pytest.mark.parametrize("levels", [{}, {"m_ii": 8.3}, {"m_i": 6.2}, {"m_i": 6.2, "m_ii": 6.2}])
def test_incomplete_marks_give_no_thresholds(levels: dict[str, float]) -> None:
    assert gauge_mark_thresholds(levels) is None


def test_flood_stages_become_watch_alert_and_serious() -> None:
    assert flood_stage_thresholds({"action": 1.5, "minor": 3.0, "moderate": 3.6, "major": 4.2}) == {
        "watch": 1.5,
        "alert": 3.0,
        "serious": 3.6,
    }
    # Without an action stage, minor flooding is the first
    assert flood_stage_thresholds({"minor": 3.0, "moderate": 3.6, "major": 4.2}) == {
        "watch": 3.0,
        "alert": 3.6,
        "serious": 4.2,
    }
    assert flood_stage_thresholds({"minor": 3.0, "moderate": 3.6}) is None
    assert flood_stage_thresholds({}) is None


# --- In a station -------------------------------------------------------------------------


def _new_station(hass: HomeAssistant, service: FakeService, **more: Any) -> MockConfigEntry:
    """An Irish station that publishes no levels, with its history not looked up yet."""
    service.series("opw", "14029", "level", 1.42)
    data = graiguenamanagh(**more)
    del data["suggested_thresholds"]
    return shared_entry(hass, data)


def _know_the_history(service: FakeService) -> None:
    days = [[int(reading.time.timestamp()), reading.value] for reading in HISTORY]
    service.know(DAYS_PATH, {"readings": days})


async def test_new_station_uses_suggested_thresholds(
    hass: HomeAssistant, service: FakeService
) -> None:
    entry = _new_station(hass, service)
    _know_the_history(service)
    await set_up(hass, entry)
    coordinator = station_coordinator(entry)

    assert station(entry).data["suggested_thresholds"]["watch"] == 1.9
    watch = hass.states.get("number.graiguenamanagh_watch_level")
    assert watch.state == "1.9"
    assert watch.attributes["suggested_value"] == 1.9
    assert hass.states.get("number.graiguenamanagh_serious_level").state == "2.0"
    stage = hass.states.get("sensor.graiguenamanagh_flood_stage")
    assert stage.attributes["typical_level_m"] == 1.0
    assert stage.attributes["record_daily_mean_m"] == 2.0
    assert stage.attributes["watch_level_m"] == 1.9
    # Storing the suggestions didn't reload the station
    assert station_coordinator(entry) is coordinator

    # A restart doesn't need the history again
    service.statuses[DAYS_PATH] = HTTPStatus.SERVICE_UNAVAILABLE
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get("number.graiguenamanagh_watch_level").state == "1.9"


async def test_user_thresholds_are_kept(hass: HomeAssistant, service: FakeService) -> None:
    mock_restore_cache_with_extra_data(hass, [WATCH_RESTORE])
    entry = _new_station(hass, service)
    _know_the_history(service)
    await set_up(hass, entry)

    watch = hass.states.get("number.graiguenamanagh_watch_level")
    assert watch.state == "1.2"
    assert watch.attributes["suggested_value"] == 1.9
    # Thresholds the user never set still move to the suggestions
    assert hass.states.get("number.graiguenamanagh_alert_level").state == "1.98"


async def test_station_without_history_has_no_thresholds(
    hass: HomeAssistant, service: FakeService
) -> None:
    entry = _new_station(hass, service)
    service.know(DAYS_PATH, {"readings": []})
    await set_up(hass, entry)

    # That it has none is stored too
    assert station(entry).data["suggested_thresholds"] == {}
    watch = hass.states.get("number.graiguenamanagh_watch_level")
    assert watch.state == "unknown"
    assert "suggested_value" not in watch.attributes
    # No levels of its own, so the stage is unknown rather than a guess
    stage = hass.states.get("sensor.graiguenamanagh_flood_stage")
    assert stage.state == "unknown"
    assert "typical_level_m" not in stage.attributes
    assert hass.states.get("sensor.graiguenamanagh_station_information").state == "fallback"


async def test_station_without_water_level_skips_history(
    hass: HomeAssistant, service: FakeService
) -> None:
    service.series("opw", "14029", "waterTemperature", 9.5)
    entry = _new_station(
        hass, service, available_sensors=["0002"], measurements={"0002": "waterTemperature"}
    )
    _know_the_history(service)
    await set_up(hass, entry)
    assert "suggested_thresholds" not in station(entry).data


async def test_alert_stage_option(hass: HomeAssistant, service: FakeService) -> None:
    entry = _new_station(hass, service)
    await set_up(hass, entry)

    # 1.42 m is above a 1.0 m watch level
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": "number.graiguenamanagh_watch_level", "value": 1.0},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert hass.states.get("sensor.graiguenamanagh_flood_stage").state == "watch"
    assert hass.states.get("binary_sensor.graiguenamanagh_flood_alert").state == "on"

    # Only alert at "alert" or above
    result = await open_settings(hass, entry)
    await hass.config_entries.options.async_configure(
        result["flow_id"], {"scan_interval": 15, "stale_hours": 3, "alert_stage": "alert"}
    )
    await hass.async_block_till_done()
    assert station_coordinator(entry).alert_stage == "alert"
    assert hass.states.get("sensor.graiguenamanagh_flood_stage").state == "watch"
    assert hass.states.get("binary_sensor.graiguenamanagh_flood_alert").state == "off"
