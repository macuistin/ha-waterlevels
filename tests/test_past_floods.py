"""The floods before, and what the water reached at a level."""

from __future__ import annotations

from datetime import timedelta
from http import HTTPStatus
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.water_levels.past_floods import READ_EVERY

from .common import station
from .fake_service import FakeService
from .service_stations import set_up, shared_entry, stored_station

pytestmark = pytest.mark.usefixtures("every_country")

FLOODS = "/v2/sources/united_states/stations/05464500/floods"
HIGHEST = "sensor.cedar_river_highest_flood"
NEXT = "sensor.cedar_river_next_flood_level"
WEATHER_SERVICE = "NOAA National Weather Service"
KNOWN: dict[str, Any] = {
    "floods": [
        {"level": 9.485, "flow": 3964.4, "date": "2008-06-13"},
        {"level": 3.661, "isPreliminary": True},
    ],
    "impacts": [
        {"level": 1.2, "text": "The bike path is under water."},
        {"level": 8.23, "text": "Water affects the hospital."},
    ],
    "floodsBy": WEATHER_SERVICE,
    "impactsBy": WEATHER_SERVICE,
}


async def _cedar_river(
    hass: HomeAssistant, service: FakeService, level: float = 1.5, **more: Any
) -> MockConfigEntry:
    service.series("united_states", "05464500", "level", level)
    entry = shared_entry(hass, stored_station("us", "05464500", "Cedar River", **more))
    await set_up(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    return entry


async def test_the_highest_flood_has_its_day_and_those_below_it(
    hass: HomeAssistant, service: FakeService
) -> None:
    service.know(FLOODS, KNOWN)
    await _cedar_river(hass, service)
    state = hass.states.get(HIGHEST)
    assert state.state == "9.485"
    told = {name: state.attributes[name] for name in ("date", "flow_m3s", "noted_by", "floods")}
    assert told == {
        "date": "2008-06-13",
        "flow_m3s": 3964.4,
        "noted_by": WEATHER_SERVICE,
        "floods": [
            {"level_m": 9.485, "date": "2008-06-13", "flow_m3s": 3964.4},
            {"level_m": 3.661, "preliminary": True},
        ],
    }


async def test_the_next_level_is_the_first_above_the_river(
    hass: HomeAssistant, service: FakeService
) -> None:
    service.know(FLOODS, KNOWN)
    await _cedar_river(hass, service)
    state = hass.states.get(NEXT)
    assert (state.state, state.attributes["reaches"]) == ("8.23", "Water affects the hospital.")
    assert state.attributes["reached_level_m"] == 1.2
    assert state.attributes["reached"] == "The bike path is under water."
    assert state.attributes["written_by"] == WEATHER_SERVICE
    assert [each["level_m"] for each in state.attributes["levels"]] == [1.2, 8.23]


@pytest.mark.parametrize(
    ("level", "shown", "missing"), [(9.0, "unknown", "reaches"), (0.4, "1.2", "reached")]
)
async def test_a_river_above_or_below_all_of_them_says_only_what_is_so(
    hass: HomeAssistant, service: FakeService, level: float, shown: str, missing: str
) -> None:
    service.know(FLOODS, KNOWN)
    await _cedar_river(hass, service, level)
    state = hass.states.get(NEXT)
    assert state.state == shown
    assert missing not in state.attributes


async def test_a_station_with_nothing_on_record_has_neither_sensor(
    hass: HomeAssistant, service: FakeService
) -> None:
    service.know(FLOODS, {"floods": [], "impacts": []})
    await _cedar_river(hass, service)
    assert hass.states.get(HIGHEST) is None
    assert hass.states.get(NEXT) is None


async def test_the_publisher_of_the_readings_is_named_where_nobody_else_is(
    hass: HomeAssistant, service: FakeService
) -> None:
    service.know(FLOODS, {"floods": [{"level": 4.0}], "impacts": []})
    entry = await _cedar_river(hass, service)
    (coordinator,) = entry.runtime_data.coordinators.values()
    assert hass.states.get(HIGHEST).attributes["noted_by"] == coordinator.manufacturer
    assert hass.states.get(NEXT) is None


async def test_they_are_asked_for_again_after_a_week_and_kept_meanwhile(
    hass: HomeAssistant, service: FakeService, freezer: FrozenDateTimeFactory
) -> None:
    service.know(FLOODS, KNOWN)
    entry = await _cedar_river(hass, service)
    service.know(FLOODS, {**KNOWN, "floods": [{"level": 10.0, "date": "2026-10-20"}]})

    async def _start_again() -> str:
        await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        return str(hass.states.get(HIGHEST).state)

    assert await _start_again() == "9.485"
    freezer.tick(READ_EVERY + timedelta(minutes=1))
    assert await _start_again() == "10.0"


@pytest.mark.parametrize("answer", [{"floods": [{}], "impacts": []}, {"other": 1}])
async def test_an_answer_in_another_form_leaves_the_station_as_it_is(
    hass: HomeAssistant, service: FakeService, answer: dict[str, Any]
) -> None:
    service.know(FLOODS, answer)
    entry = await _cedar_river(hass, service)
    assert "past_floods" not in station(entry).data
    assert hass.states.get("sensor.cedar_river_water_level").state == "1.5"


async def test_a_service_that_has_no_floods_yet_is_asked_again_at_the_next_start(
    hass: HomeAssistant, service: FakeService
) -> None:
    service.know(FLOODS, KNOWN)
    service.statuses[FLOODS] = HTTPStatus.NOT_FOUND
    entry = await _cedar_river(hass, service)
    assert hass.states.get(HIGHEST) is None
    del service.statuses[FLOODS]
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(HIGHEST).state == "9.485"


async def test_a_station_with_no_level_is_not_asked(
    hass: HomeAssistant, service: FakeService
) -> None:
    service.know(FLOODS, KNOWN)
    service.series("united_states", "05464500", "flow", 12.0)
    more = {"available_sensors": ["discharge"], "measurements": {"discharge": "flow"}}
    entry = await _cedar_river(hass, service, **more)
    assert "past_floods" not in station(entry).data
