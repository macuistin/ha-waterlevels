"""A change that adds sensors reaches the stations already added, with no re-adding."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
import pytest

from custom_components.water_levels.const import (
    CONF_AVAILABLE_SENSORS,
    CONF_LATITUDE,
    CONF_SENSORS_VERSION,
    CONF_SERIES,
    CONF_STATION_INFO,
    WATER_LEVEL,
)
from custom_components.water_levels.country import Found
from custom_components.water_levels.look_up import merge_sensors
from custom_components.water_levels.stations import async_store_in_station, stations_of

from .fake_country import STATIONS, FakeProvider, country_entry, station_data

pytestmark = pytest.mark.usefixtures("fake_country")


@pytest.fixture
def new_sensor(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The fake source now offers a second sensor; the list records each station looked up."""
    looked_up: list[str] = []

    async def with_new_sensor(self: FakeProvider, found: Found) -> dict[str, Any]:
        looked_up.append(found.ref)
        return {**station_data(found), CONF_AVAILABLE_SENSORS: [WATER_LEVEL, "discharge"]}

    monkeypatch.setattr(FakeProvider, "async_station_data", with_new_sensor)
    monkeypatch.setattr(FakeProvider, "sensors_version", 2)
    return looked_up


def _stored(entry: Any, ref: str) -> Any:
    return next(each for each in stations_of(entry) if each.unique_id == f"fake_{ref}").data


async def test_a_station_added_before_the_change_gets_the_new_sensor(
    hass: HomeAssistant, new_sensor: list[str]
) -> None:
    entry = country_entry(hass, "A1", "B2")
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert new_sensor == ["A1", "B2"]
    for ref in ("A1", "B2"):
        stored = _stored(entry, ref)
        assert stored[CONF_AVAILABLE_SENSORS] == [WATER_LEVEL, "discharge"]
        assert stored[CONF_SENSORS_VERSION] == 2


async def test_a_station_is_looked_up_once_not_at_every_setup(
    hass: HomeAssistant, new_sensor: list[str]
) -> None:
    entry = country_entry(hass, "A1")
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert new_sensor == ["A1"]


async def test_a_station_already_up_to_date_is_not_looked_up(
    hass: HomeAssistant, new_sensor: list[str]
) -> None:
    entry = country_entry(hass, "A1")
    (saved,) = stations_of(entry)
    async_store_in_station(hass, entry, saved.station_id, {**saved.data, CONF_SENSORS_VERSION: 2})
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert new_sensor == []
    assert _stored(entry, "A1")[CONF_AVAILABLE_SENSORS] == [WATER_LEVEL]


async def test_a_source_that_cannot_be_read_is_tried_again_next_time(
    hass: HomeAssistant, new_sensor: list[str]
) -> None:
    entry = country_entry(hass, "A1", "B2")
    FakeProvider.down = True
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert new_sensor == []
    assert CONF_SENSORS_VERSION not in _stored(entry, "A1")

    FakeProvider.down = False
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert _stored(entry, "A1")[CONF_SENSORS_VERSION] == 2


async def test_a_station_the_source_no_longer_lists_is_left_alone(
    hass: HomeAssistant, new_sensor: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    async def search(self: FakeProvider, latitude: float, longitude: float, radius: float) -> list:
        return [STATIONS["B2"]]

    monkeypatch.setattr(FakeProvider, "async_search", search)
    entry = country_entry(hass, "A1")
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert new_sensor == []
    assert _stored(entry, "A1")[CONF_AVAILABLE_SENSORS] == [WATER_LEVEL]


async def test_a_station_with_no_position_is_left_alone(
    hass: HomeAssistant, new_sensor: list[str]
) -> None:
    entry = country_entry(hass, "A1")
    (saved,) = stations_of(entry)
    async_store_in_station(hass, entry, saved.station_id, {**saved.data, CONF_LATITUDE: None})
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert new_sensor == []


def test_a_new_look_only_adds_sensors_and_series() -> None:
    stored = {
        "station_name": "Mine",
        CONF_AVAILABLE_SENSORS: ["0001", "gone"],
        CONF_SERIES: {"0001": 1, "gone": 3},
        CONF_STATION_INFO: {"levels": {"watch": 1.0}},
    }
    fresh = {
        "station_name": "Renamed",
        CONF_AVAILABLE_SENSORS: ["0001", "new"],
        CONF_SERIES: {"0001": 9, "new": 2},
        CONF_STATION_INFO: {},
    }
    fresh_low = {**fresh, CONF_STATION_INFO: {"levels": {"mnw": 1.5, "watch": 9.0}}}
    # A low level is added; a published level the station already had is never replaced
    assert merge_sensors(stored, fresh_low)[CONF_STATION_INFO] == {
        "levels": {"watch": 1.0, "mnw": 1.5}
    }
    assert merge_sensors({"station_name": "Mine"}, fresh_low)[CONF_STATION_INFO] == {
        "levels": {"mnw": 1.5}
    }
    assert merge_sensors(stored, fresh) == {
        "station_name": "Mine",
        CONF_AVAILABLE_SENSORS: ["0001", "gone", "new"],
        CONF_SERIES: {"0001": 1, "new": 2, "gone": 3},
        CONF_STATION_INFO: {"levels": {"watch": 1.0}},
    }
