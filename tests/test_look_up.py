"""Stations that can't be looked up or read never hold up the others."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from datetime import timedelta
from http import HTTPStatus
from typing import Any
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

from custom_components.water_levels.api import WaterlevelError
from custom_components.water_levels.const import DOMAIN
from custom_components.water_levels.look_up import (
    AT_ONCE,
    LOOK_UP_AGAIN,
    LOOK_UP_FOR,
    async_ask_about,
)
from custom_components.water_levels.service_api import PASS_URL
from custom_components.water_levels.stations import Station

from .common import coordinator, station_ids
from .fake_service import FakeService
from .service_stations import graiguenamanagh, set_up, shared_entry, stored_station

LEVEL = "sensor.graiguenamanagh_water_level"
KINGSTON = {"id": "3400TH", "name": "Kingston", "lat": 51.4, "lon": -0.3, "sensors": ["level"]}
# As the service describes a country that this integration has no line for
FAROE = {
    "code": "faroe",
    "country": "FO",
    "name": {"en": "Faroe Islands"},
    "publisher": "Landsverk",
    "credit": "Landsverk",
    "licence": {"title": "Open"},
    "website": "https://example.org",
    "cadenceSeconds": 900,
}


@pytest.fixture
def irish(service: FakeService) -> FakeService:
    """The service, with an Irish station that can be read."""
    service.series("opw", "14029", "level", 1.5)
    return service


def not_looked_up(ref: str = "3400TH", name: str = "Kingston") -> dict[str, Any]:
    """An English station of a version before the service, which has to be looked up."""
    data = stored_station("ea", ref, name, sensors_version=1)
    del data["service_station"]
    return data


def notice(hass: HomeAssistant, issue_id: str) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(DOMAIN, issue_id)


async def later(hass: HomeAssistant, frozen_now: FrozenDateTimeFactory, by: timedelta) -> None:
    frozen_now.tick(by)
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


# --- A country nobody knows --------------------------------------------------------------


async def test_a_country_the_service_dropped_stops_no_other(
    hass: HomeAssistant, irish: FakeService
) -> None:
    irish.know("/v2/sources", {"sources": []})
    irish.know("/v2/coverage", {"areas": []})
    entry = shared_entry(hass, graiguenamanagh(), stored_station("atlantis", "1", "Poseidonis"))
    await set_up(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(LEVEL).state == "1.5"
    lost = station_ids(entry)[1]
    raised = notice(hass, f"station_not_in_service_{entry.entry_id}_{lost}")
    assert raised is not None
    assert raised.translation_placeholders == {"station": "Poseidonis"}


async def test_a_country_not_known_yet_is_read_once_the_service_describes_it(
    hass: HomeAssistant, irish: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    irish.series("faroe", "1", "level", 0.4)
    entry = shared_entry(hass, graiguenamanagh(), stored_station("faroe", "1", "Tórshavn"))
    await set_up(hass, entry)
    assert hass.states.get(LEVEL).state == "1.5"
    # The service said nothing, which is not the same as having no such country
    assert not [key for key in ir.async_get(hass).issues if key[0] == DOMAIN]

    irish.know("/v2/sources", {"sources": [FAROE]})
    irish.know("/v2/coverage", {"areas": []})
    await later(hass, frozen_now, LOOK_UP_AGAIN)
    assert hass.states.get("sensor.torshavn_water_level").state == "0.4"


async def test_a_dropped_country_is_reported_while_the_others_run(
    hass: HomeAssistant, irish: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    entry = shared_entry(hass, graiguenamanagh(), stored_station("atlantis", "1", "Poseidonis"))
    await set_up(hass, entry)
    irish.know("/v2/sources", {"sources": []})
    irish.know("/v2/coverage", {"areas": []})
    await later(hass, frozen_now, LOOK_UP_AGAIN)
    lost = station_ids(entry)[1]
    assert notice(hass, f"station_not_in_service_{entry.entry_id}_{lost}") is not None


# --- A station that waits ----------------------------------------------------------------


async def test_a_station_that_waits_leaves_the_others_alone(
    hass: HomeAssistant, irish: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    entry = shared_entry(hass, graiguenamanagh(), not_looked_up())
    await set_up(hass, entry)
    before = coordinator(entry)
    for _ in range(12):
        await later(hass, frozen_now, LOOK_UP_AGAIN)
        assert hass.states.get(LEVEL).state == "1.5"
    # Never loaded again, as nothing was found
    assert coordinator(entry) is before

    irish.stations("ea", KINGSTON)
    irish.series("ea", "3400TH", "level", 2.5)
    await later(hass, frozen_now, timedelta(hours=1))
    assert hass.states.get("sensor.kingston_water_level").state == "2.5"
    assert hass.states.get(LEVEL).state == "1.5"


async def test_a_list_that_cannot_be_read_is_asked_for_once(
    hass: HomeAssistant, irish: FakeService
) -> None:
    refs = [f"{number}TH" for number in range(12)]
    entry = shared_entry(hass, graiguenamanagh(), *(not_looked_up(ref, ref) for ref in refs))
    with patch(
        "custom_components.water_levels.service_api.ServiceClient.stations",
        side_effect=WaterlevelError("down"),
    ) as asked:
        await set_up(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert asked.call_count == 1


class _SlowProvider:
    """Counts how many stations are asked about at the same time."""

    def __init__(self) -> None:
        self.now = self.most = 0

    async def async_know_stations(self) -> None:
        """Nothing is needed first."""

    async def async_redetect(self, station: Station) -> Mapping[str, Any]:
        self.now += 1
        self.most = max(self.most, self.now)
        await asyncio.sleep(0)
        if station.title == "stuck":
            await asyncio.Event().wait()
        self.now -= 1
        return {}


async def test_a_few_stations_are_asked_about_at_a_time_and_a_stuck_one_waits(
    frozen_now: FrozenDateTimeFactory,
) -> None:
    names = [f"station {number}" for number in range(12)] + ["stuck"]
    stations = [Station(name, name, {"source": "slow"}) for name in names]
    provider = _SlowProvider()
    asked = asyncio.ensure_future(async_ask_about({"slow": provider}, stations))
    for _ in range(100):
        await asyncio.sleep(0)
    frozen_now.tick(LOOK_UP_FOR + 1)
    answers = await asked
    assert provider.most == AT_ONCE
    assert [station.title for station, _ in answers] == names[:-1]


# --- Answers in another form -------------------------------------------------------------


@pytest.mark.parametrize(
    "record", [{"flowExceeded": {"p": 1}}, {"flowExceeded": {"5": None}}, {"flowExceeded": [1]}]
)
async def test_odd_flows_do_not_stop_a_station(
    hass: HomeAssistant, irish: FakeService, record: dict[str, Any]
) -> None:
    irish.know("/v2/sources/opw/stations/14029/record", record)
    station = graiguenamanagh(
        available_sensors=["0001", "discharge"], measurements={"0001": "level", "discharge": "flow"}
    )
    del station["flow_percentiles"]
    entry = shared_entry(hass, station)
    await set_up(hass, entry)
    assert hass.states.get(LEVEL).state == "1.5"


@pytest.mark.parametrize(
    "document",
    [
        {"stations": None},
        {"stations": [None, "x", {"id": "1"}, {**KINGSTON, "sensors": None}]},
        {"stations": [{**KINGSTON, "lat": "north"}, {**KINGSTON, "alsoMeasured": 3}]},
    ],
)
async def test_an_odd_list_of_stations_stops_no_other_station(
    hass: HomeAssistant, irish: FakeService, document: dict[str, Any]
) -> None:
    irish.know("/v2/sources/ea/stations", document)
    entry = shared_entry(hass, graiguenamanagh(), not_looked_up())
    await set_up(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(LEVEL).state == "1.5"


@pytest.mark.parametrize("given", [{"sources": None}, {"sources": 3}])
async def test_an_odd_description_of_the_countries_stops_no_station(
    hass: HomeAssistant, irish: FakeService, given: dict[str, Any]
) -> None:
    irish.know("/v2/sources", given)
    irish.know("/v2/coverage", {"areas": None})
    entry = shared_entry(hass, graiguenamanagh(), stored_station("faroe", "1", "Tórshavn"))
    await set_up(hass, entry)
    assert hass.states.get(LEVEL).state == "1.5"


# --- A service that takes no more homes --------------------------------------------------


async def test_a_refused_home_is_told_that_the_service_is_full(
    hass: HomeAssistant, irish: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    irish.stations("ea", KINGSTON)
    irish.series("ea", "3400TH", "level", 2.5)
    irish.pass_refusal = AiohttpClientMockResponse(
        "post", PASS_URL, status=HTTPStatus.FORBIDDEN, json={"error": "installations_full"}
    )
    entry = shared_entry(hass, not_looked_up())
    await set_up(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.error_reason_translation_key == "service_full"
    assert notice(hass, "service_full") is not None

    irish.pass_refusal = None
    frozen_now.tick(timedelta(minutes=2))
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED
    assert notice(hass, "service_full") is None
