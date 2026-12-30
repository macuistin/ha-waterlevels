"""The sewer overflows beside each station: what is asked, kept and shown."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.water_levels.diagnostics import async_get_config_entry_diagnostics
from custom_components.water_levels.overflows import DATA_CHECKED, parse_overflows

from .fake_service import FakeService
from .service_stations import graiguenamanagh, set_up, shared_entry

ENTITY = "binary_sensor.graiguenamanagh_sewer_overflow"
NOW = int(datetime.fromisoformat("2026-10-19T18:00:00+00:00").timestamp())


def spill(**more: Any) -> dict[str, Any]:
    """An overflow as the service gives it."""
    return {
        "company": "Thames Water",
        "water": "River Thames",
        "isRunning": True,
        "startedAt": NOW,
        "kilometres": 1.2,
        "isOnThisRiver": True,
        **more,
    }


def told(*overflows: dict[str, Any], **more: Any) -> dict[str, Any]:
    """What the service says of one station."""
    return {
        "watched": 3,
        "notKnown": 0,
        "running": sum(each["isRunning"] for each in overflows),
        "overflows": list(overflows),
        "companies": ["Thames Water"],
        **more,
    }


@pytest.fixture
def monitored(service: FakeService) -> FakeService:
    """The service with a station in a country whose overflows are published."""
    service.series("opw", "14029", "level", 1.2, 1.3)
    described = {
        "code": "opw",
        "country": "IE",
        "name": {"en": "Ireland"},
        "publisher": "OPW",
        "credit": "OPW",
        "licence": {"title": "CC BY 4.0"},
        "website": "https://waterlevel.ie",
        "cadenceSeconds": 900,
        "offers": ["overflows"],
    }
    service.know("/v2/sources", {"sources": [described]})
    service.know("/v2/coverage", {"areas": []})
    service.overflows = {"14029": told()}
    return service


async def _pass(hass: HomeAssistant, freezer: FrozenDateTimeFactory, **time: float) -> None:
    freezer.tick(timedelta(**time))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


async def _add_station(hass: HomeAssistant) -> MockConfigEntry:
    entry = shared_entry(hass, graiguenamanagh())
    await set_up(hass, entry)
    return entry


def _state(hass: HomeAssistant) -> State:
    state = hass.states.get(ENTITY)
    assert state is not None
    return state


async def test_a_running_overflow_is_on_and_listed(
    hass: HomeAssistant, monitored: FakeService
) -> None:
    monitored.overflows["14029"] = told(
        spill(), spill(isRunning=False, endedAt=NOW, water=None, startedAt=None)
    )
    await _add_station(hass)
    shown = _state(hass)
    assert shown.state == "on"
    assert shown.attributes["attribution"] == "Overflow monitors of Thames Water"
    assert shown.attributes["monitors"] == 3
    running, ran = shown.attributes["overflows"]
    assert running == {
        "company": "Thames Water",
        "water": "River Thames",
        "running": True,
        "on_this_river": True,
        "distance_km": 1.2,
        "started": datetime.fromisoformat("2026-10-19T18:00:00+00:00"),
    }
    assert "water" not in ran
    assert "started" not in ran
    assert monitored.overflow_questions == [{"stations": [{"source": "opw", "id": "14029"}]}]


@pytest.mark.parametrize(
    ("answer", "state"),
    [
        (told(), "off"),
        (told(notKnown=1), "unknown"),
        (told(failed=["Thames Water"]), "unknown"),
    ],
)
async def test_it_is_off_only_when_every_monitor_answered(
    hass: HomeAssistant, monitored: FakeService, answer: dict[str, Any], state: str
) -> None:
    monitored.overflows["14029"] = answer
    await _add_station(hass)
    assert _state(hass).state == state


async def test_a_station_with_no_monitor_near_has_no_entity(
    hass: HomeAssistant, monitored: FakeService
) -> None:
    monitored.overflows["14029"] = told(watched=0, companies=[])
    await _add_station(hass)
    assert hass.states.get(ENTITY) is None


async def test_nobody_is_asked_about_a_country_that_publishes_none(
    hass: HomeAssistant, monitored: FakeService
) -> None:
    monitored.know("/v2/sources", {"sources": []})
    await _add_station(hass)
    assert monitored.overflow_questions == []
    assert hass.states.get(ENTITY) is None


async def test_it_is_unknown_after_an_hour_without_an_answer_and_keeps_its_entity(
    hass: HomeAssistant, monitored: FakeService, freezer: FrozenDateTimeFactory
) -> None:
    entry = await _add_station(hass)
    monitored.reads_overflows = False
    await _pass(hass, freezer, minutes=30)
    assert _state(hass).state == "off"
    await _pass(hass, freezer, minutes=45)
    assert _state(hass).state == "unknown"
    # A restart while the service can't be asked
    hass.data.pop(DATA_CHECKED)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert _state(hass).state == "unknown"
    assert er.async_get(hass).async_get(ENTITY) is not None


async def test_what_there_was_no_time_for_is_asked_again_at_once(
    hass: HomeAssistant, monitored: FakeService
) -> None:
    monitored.puts_off_overflows = {"14029"}
    await _add_station(hass)
    assert len(monitored.overflow_questions) == 2
    assert _state(hass).state == "off"


async def test_an_answer_with_another_form_is_not_read_as_none(
    hass: HomeAssistant, monitored: FakeService
) -> None:
    monitored.overflows["14029"] = {"watched": 3}
    await _add_station(hass)
    assert hass.states.get(ENTITY) is None
    assert parse_overflows({"watched": 3}) is None


async def test_diagnostics_hold_what_was_told(hass: HomeAssistant, monitored: FakeService) -> None:
    monitored.overflows["14029"] = told(spill())
    entry = await _add_station(hass)
    shown = await async_get_config_entry_diagnostics(hass, entry)
    (station,) = shown["sewer_overflows"].values()
    assert station["running"] == 1
    assert station["listed"][0]["company"] == "Thames Water"
