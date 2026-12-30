"""The triggers of the automation editor, on a Home Assistant that has them."""

from __future__ import annotations

import importlib
import json
from pathlib import Path
import sys
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import async_mock_service
import yaml

from custom_components.water_levels.const import DOMAIN
from custom_components.water_levels.trigger import async_get_triggers

from .common import device
from .fake_service import FakeService
from .service_stations import graiguenamanagh, set_up, shared_entry

PACKAGE = Path(__file__).parents[1] / "custom_components" / DOMAIN
STAGE = "sensor.graiguenamanagh_flood_stage"
TREND = "sensor.graiguenamanagh_water_level_trend"
WARNING = "binary_sensor.graiguenamanagh_official_warning"


@pytest.fixture
def entity_triggers() -> None:
    pytest.importorskip("probatio", reason="Home Assistant has entity triggers since 2026.10")


async def _station(hass: HomeAssistant, service: FakeService) -> str:
    """A station on the page, by the id of its device."""
    service.series("opw", "14029", "level", 1.0)
    await set_up(hass, shared_entry(hass, graiguenamanagh()))
    found = device(hass, "14029")
    assert found is not None
    return found.id


async def _automation(hass: HomeAssistant, device_id: str, name: str, **options: Any) -> list[Any]:
    """The calls of an automation that is started by a trigger on the whole station."""
    calls = async_mock_service(hass, "test", "told")
    trigger = {
        "trigger": f"{DOMAIN}.{name}",
        "target": {"device_id": device_id},
        "options": options,
    }
    told = {"entity": "{{ trigger.entity_id }}"}
    action = {"action": "test.told", "data": told}
    automation = {"automation": {"triggers": [trigger], "actions": [action]}}
    assert await async_setup_component(hass, "automation", automation)
    await hass.async_block_till_done()
    assert hass.states.async_entity_ids("automation")
    return calls


@pytest.mark.usefixtures("entity_triggers")
@pytest.mark.parametrize(
    ("name", "options", "entity_id", "states", "times"),
    [
        # Past the stage counts as reaching it, and going on up is not news
        ("flood_stage_reached", {"stage": "alert"}, STAGE, ["watch", "serious", "alert"], 1),
        ("flood_stage_reached", {"stage": "alert"}, STAGE, ["watch", "alert", "watch", "alert"], 2),
        ("fell_below_flood_stage", {"stage": "alert"}, STAGE, ["serious", "alert", "watch"], 1),
        ("rising_fast", {"rate": 0.1}, TREND, ["0.05", "0.2", "0.3", "0.05", "0.11"], 2),
        ("water_became_low", {}, "binary_sensor.graiguenamanagh_low_water", ["off", "on"], 1),
        ("station_went_quiet", {}, "binary_sensor.graiguenamanagh_data_stale", ["off", "on"], 1),
        # What was not known before is no change
        (
            "station_went_quiet",
            {},
            "binary_sensor.graiguenamanagh_data_stale",
            ["unknown", "on"],
            0,
        ),
    ],
)
async def test_a_trigger_of_a_station_fires_once_for_each_time_it_comes_true(
    hass: HomeAssistant,
    service: FakeService,
    name: str,
    options: dict[str, Any],
    entity_id: str,
    states: list[str],
    times: int,
) -> None:
    device_id = await _station(hass, service)
    hass.states.async_set(entity_id, states[0])
    calls = await _automation(hass, device_id, name, **options)
    for state in states[1:]:
        hass.states.async_set(entity_id, state)
        await hass.async_block_till_done()
    assert [call.data["entity"] for call in calls] == [entity_id] * times


@pytest.mark.usefixtures("entity_triggers")
async def test_the_triggers_and_what_the_editor_shows_of_them_are_the_same(
    hass: HomeAssistant, service: FakeService
) -> None:
    from homeassistant.helpers.trigger import async_get_all_descriptions

    await _station(hass, service)
    assert await async_setup_component(hass, "automation", {})
    described = await async_get_all_descriptions(hass)
    ours = {name for name in described if name.startswith(f"{DOMAIN}.")}
    assert ours == {f"{DOMAIN}.{name}" for name in await async_get_triggers(hass)}
    assert all(described[name] for name in ours)


@pytest.mark.usefixtures("entity_triggers")
def test_each_trigger_watches_an_entity_we_have() -> None:
    from custom_components.water_levels.station_triggers import TRIGGERS

    named = json.loads((PACKAGE / "strings.json").read_text(encoding="utf-8"))["entity"]
    assert {trigger._watched for trigger in TRIGGERS.values()} <= {
        *named["sensor"],
        *named["binary_sensor"],
    }


async def test_an_older_home_assistant_has_none(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "custom_components.water_levels.station_triggers", None)
    monkeypatch.delitem(sys.modules, "custom_components.water_levels.trigger")
    older = importlib.import_module("custom_components.water_levels.trigger")
    assert await older.async_get_triggers(hass) == {}


@pytest.mark.usefixtures("entity_triggers")
def test_each_trigger_is_described_and_documented() -> None:
    from custom_components.water_levels.station_triggers import TRIGGERS

    described = yaml.safe_load((PACKAGE / "triggers.yaml").read_text(encoding="utf-8"))
    words = json.loads((PACKAGE / "strings.json").read_text(encoding="utf-8"))["triggers"]
    icons = json.loads((PACKAGE / "icons.json").read_text(encoding="utf-8"))["triggers"]
    documented = (PACKAGE.parents[1] / "docs" / "automations.md").read_text(encoding="utf-8")

    offered = {key: value for key, value in described.items() if not key.startswith(".")}
    assert set(TRIGGERS) == set(offered) == set(words) == set(icons)
    for key, texts in words.items():
        assert texts["description"]
        assert set(texts["fields"]) == set(offered[key]["fields"])
        assert f"| **{texts['name']}** |" in documented
