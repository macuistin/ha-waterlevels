"""Tests for what earlier versions stored about a station from OPW Hydro-Data, which it keeps."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from .common import coordinator as station_coordinator
from .fake_service import FakeService
from .service_stations import graiguenamanagh, set_up, shared_entry

STATION_INFO = {
    "details": {"catchment": "BARROW", "catchment_area_km2": 113.0},
    "levels": {"p01": 1.5, "annual_max_median": 2.5, "annual_max_highest": 3.25},
}


@pytest.fixture
async def entry(hass: HomeAssistant, service: FakeService) -> MockConfigEntry:
    """A station with its catchment and its OPW alarm levels."""
    service.series("opw", "14029", "level", 1.42)
    entry = shared_entry(hass, graiguenamanagh(suggested_thresholds={}, station_info=STATION_INFO))
    await set_up(hass, entry)
    return entry


async def test_the_details_are_shown(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    attrs = hass.states.get("sensor.graiguenamanagh_flood_stage").attributes
    assert attrs["catchment"] == "BARROW"
    assert attrs["catchment_area_km2"] == 113.0
    assert attrs["median_annual_maximum_m"] == 2.5
    assert attrs["highest_annual_maximum_m"] == 3.25


async def test_alarm_levels_set_the_default_thresholds(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    for stage, expected in (("watch", 1.5), ("alert", 2.5), ("serious", 3.25)):
        assert hass.states.get(f"number.graiguenamanagh_{stage}_level").state == str(expected)
    info = hass.states.get("sensor.graiguenamanagh_station_information")
    assert info.state == "alarm_levels"
    assert info.attributes["catchment"] == "BARROW"
    assert info.attributes["exceeded_1_percent_level_m"] == 1.5
    assert info.attributes["median_annual_maximum_m"] == 2.5
    assert info.attributes["highest_annual_maximum_m"] == 3.25
    assert info.attributes["default_watch_level_m"] == 1.5
    assert info.attributes["default_alert_level_m"] == 2.5
    assert info.attributes["default_serious_level_m"] == 3.25


async def test_a_threshold_the_user_set_beats_the_alarm_levels(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    coordinator = station_coordinator(entry)
    coordinator.set_threshold("alert", 2.0)
    coordinator._apply_default_thresholds()
    assert coordinator.get_threshold("alert") == 2.0
    assert coordinator.get_threshold("watch") == 1.5
