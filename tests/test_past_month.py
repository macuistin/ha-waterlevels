"""Tests for the last 30 days, which a station just added gets in Home Assistant's statistics."""

from __future__ import annotations

from datetime import datetime, timedelta
from http import HTTPStatus
from typing import Any

from homeassistant.components.recorder.statistics import statistics_during_period
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.recorder import get_instance
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.water_levels.const import DOMAIN, SPW_URL
from custom_components.water_levels.stations import stations_of

from .fake_service import NOW, FakeService
from .service_stations import graiguenamanagh, set_up, shared_entry, stored_station

LEVEL = "sensor.graiguenamanagh_water_level"
SERIES = "/v2/sources/opw/stations/14029/series?sensor=level"
THIS_HOUR = NOW.replace(minute=0)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(recorder_mock: Any, enable_custom_integrations: None) -> None:
    """In place of the one every test has, as the recorder must be there first."""


def _month(service: FakeService, *values: float, until: datetime = NOW, every: int = 60) -> None:
    first = until - timedelta(minutes=every * (len(values) - 1))
    times = [first + timedelta(minutes=every * at) for at in range(len(values))]
    given = [[int(at.timestamp()), value] for at, value in zip(times, values, strict=True)]
    service.know(f"{SERIES}&span=month", {"readings": given})


async def _averages(hass: HomeAssistant, entity_id: str = LEVEL) -> dict[datetime, dict[str, Any]]:
    await async_wait_recording_done(hass)
    first = NOW - timedelta(days=60)
    rows = await get_instance(hass).async_add_executor_job(
        lambda: statistics_during_period(
            hass, first, NOW, {entity_id}, "hour", None, {"mean", "min", "max"}
        )
    )
    return {
        datetime.fromtimestamp(row["start"], NOW.tzinfo): row for row in rows.get(entity_id, [])
    }


def _still_wanted(entry: MockConfigEntry) -> bool:
    return bool(stations_of(entry)[0].data["wants_past_month"])


async def _add(hass: HomeAssistant, service: FakeService, **more: Any) -> MockConfigEntry:
    service.series("opw", "14029", "level", 1.0)
    entry = shared_entry(hass, graiguenamanagh(wants_past_month=True, **more))
    await set_up(hass, entry)
    return entry


async def test_a_new_station_has_its_last_month(hass: HomeAssistant, service: FakeService) -> None:
    _month(service, 0.7, 0.8, 0.9, 1.0)
    entry = await _add(hass, service)
    averages = await _averages(hass)
    # The hour going on is Home Assistant's own to average
    assert {at: row["mean"] for at, row in averages.items()} == {
        THIS_HOUR - timedelta(hours=3): 0.7,
        THIS_HOUR - timedelta(hours=2): 0.8,
        THIS_HOUR - timedelta(hours=1): 0.9,
    }
    assert not _still_wanted(entry)


async def test_the_readings_of_an_hour_are_averaged(
    hass: HomeAssistant, service: FakeService
) -> None:
    _month(service, 1.0, 1.5, 2.0, until=THIS_HOUR - timedelta(minutes=10), every=20)
    await _add(hass, service)
    [row] = (await _averages(hass)).values()
    assert (row["min"], row["mean"], row["max"]) == (1.0, 1.5, 2.0)


async def test_nothing_older_than_a_month_is_written(
    hass: HomeAssistant, service: FakeService
) -> None:
    _month(service, 1.0, until=NOW - timedelta(days=31))
    entry = await _add(hass, service)
    assert await _averages(hass) == {}
    assert not _still_wanted(entry)


async def test_a_month_is_in_the_unit_the_sensor_shows(
    hass: HomeAssistant, service: FakeService
) -> None:
    hass.config.units = US_CUSTOMARY_SYSTEM
    _month(service, 1.0, 1.0)
    await _add(hass, service)
    state = hass.states.get(LEVEL)
    assert state is not None
    assert state.attributes["unit_of_measurement"] == "ft"
    [row] = (await _averages(hass)).values()
    assert row["mean"] == pytest.approx(3.281, abs=0.001)


async def test_the_hours_home_assistant_has_are_kept(
    hass: HomeAssistant, service: FakeService
) -> None:
    _month(service, 1.0, 1.0, 1.0)
    entry = await _add(hass, service)
    await _averages(hass)
    _month(service, 5.0, 5.0, 5.0, 5.0)
    station = stations_of(entry)[0]
    hass.config_entries.async_update_entry(
        entry,
        data={
            **entry.data,
            "held_stations": {
                station.station_id: {
                    "title": station.title,
                    "unique_id": station.unique_id,
                    "data": {**station.data, "wants_past_month": True},
                }
            },
        },
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert [row["mean"] for row in (await _averages(hass)).values()] == [5.0, 1.0, 1.0]


async def test_a_month_that_can_not_be_read_is_tried_at_the_next_start(
    hass: HomeAssistant, service: FakeService
) -> None:
    _month(service, 0.7, 0.8)
    service.statuses[f"{SERIES}&span=month"] = HTTPStatus.BAD_GATEWAY
    entry = await _add(hass, service)
    assert _still_wanted(entry)
    del service.statuses[f"{SERIES}&span=month"]
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(await _averages(hass)) == 1
    assert not _still_wanted(entry)


async def test_a_month_that_can_not_be_read_is_tried_again_within_hours(
    hass: HomeAssistant, service: FakeService, frozen_now: Any
) -> None:
    _month(service, 0.7, 0.8)
    service.statuses[f"{SERIES}&span=month"] = HTTPStatus.BAD_GATEWAY
    entry = await _add(hass, service)
    await _pass(hass, frozen_now, timedelta(hours=1))
    assert _still_wanted(entry)
    del service.statuses[f"{SERIES}&span=month"]
    await _pass(hass, frozen_now, timedelta(hours=6))
    assert not _still_wanted(entry)


async def _pass(hass: HomeAssistant, clock: Any, wait: timedelta) -> None:
    clock.tick(wait + timedelta(seconds=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_a_publisher_with_no_past_is_asked_once(
    hass: HomeAssistant, service: FakeService
) -> None:
    entry = await _add(hass, service)
    assert await _averages(hass) == {}
    assert not _still_wanted(entry)


async def test_a_sensor_switched_off_is_not_asked_for(
    hass: HomeAssistant, service: FakeService
) -> None:
    _month(service, 0.7, 0.8)
    er.async_get(hass).async_get_or_create(
        "sensor",
        DOMAIN,
        "water_levels_14029_0001",
        suggested_object_id="graiguenamanagh_water_level",
        disabled_by=er.RegistryEntryDisabler.USER,
    )
    entry = await _add(hass, service)
    assert await _averages(hass) == {}
    assert not _still_wanted(entry)


async def test_a_station_from_before_is_left_as_it_is(
    hass: HomeAssistant, service: FakeService
) -> None:
    _month(service, 0.7, 0.8)
    service.series("opw", "14029", "level", 1.0)
    await set_up(hass, shared_entry(hass, graiguenamanagh()))
    assert await _averages(hass) == {}


@pytest.mark.usefixtures("every_country")
async def test_a_country_read_from_its_publisher_gives_its_month_too(
    hass: HomeAssistant, service: FakeService, aioclient_mock: AiohttpClientMocker
) -> None:
    # Our service has no Wallonia, so its publisher is asked for the days before
    readings = [[(THIS_HOUR - timedelta(hours=hour)).isoformat(), hour / 10] for hour in (3, 2, 0)]
    aioclient_mock.get(
        f"{SPW_URL}?request=getTimeseriesValues", json=[{"ts_id": "1", "data": readings}]
    )
    station = stored_station(
        "spw",
        "L7840",
        "Braine l'Alleud",
        series={"0001": 1},
        station_info={},
        wants_past_month=True,
    )
    entry = shared_entry(hass, station)
    await set_up(hass, entry)
    averages = await _averages(hass, "sensor.braine_l_alleud_water_level")
    assert [row["mean"] for row in averages.values()] == [0.3, 0.2]
    assert any(call[1].query.get("period") == "P30D" for call in aioclient_mock.mock_calls)
    assert not _still_wanted(entry)
