"""The official warnings of each station: what is asked, kept and shown."""

from __future__ import annotations

import asyncio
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
from custom_components.water_levels.issuers import Issuer, parse_issuer
from custom_components.water_levels.official_warnings import DATA_CHECKED, parse_warnings
from custom_components.water_levels.service_catalogue import STORAGE_KEY, async_get_catalogue

from .fake_service import FakeService
from .service_stations import graiguenamanagh, set_up, shared_entry, stored_station

WARNING = "binary_sensor.graiguenamanagh_official_warning"
GRADE = "sensor.graiguenamanagh_official_warning_grade"
LEVEL = "/v2/sources/opw/stations/14029/series?sensor=level"
NOW = int(datetime.fromisoformat("2026-10-19T18:30:00+00:00").timestamp())
HOUR = 3600
MET_EIREANN = {
    "by": "Met Éireann",
    "page": "https://www.met.ie/warnings",
    "picked": {
        "from": "ireland",
        "by": "Met Éireann",
        "page": "https://www.met.ie/warnings",
        "credit": "Copyright Met Éireann",
    },
}


def described(code: str = "opw", **warnings: Any) -> dict[str, Any]:
    """A country as the service describes it, with who warns there."""
    return {
        "code": code,
        "country": "IE",
        "name": {"en": "Ireland"},
        "publisher": "OPW",
        "credit": "OPW",
        "licence": {"title": "CC BY 4.0"},
        "website": "https://waterlevel.ie",
        "cadenceSeconds": 900,
        "offers": [],
        "warnings": warnings,
    }


def warning(headline: str = "Rain warning for Kilkenny", **more: Any) -> dict[str, Any]:
    """A warning as the service gives it."""
    return {
        "id": headline,
        "grade": "middle",
        "language": "en",
        "headline": headline,
        "text": "Heavy rain, with river flooding.",
        "place": "Kilkenny",
        "issued": NOW - HOUR,
        "ends": NOW + 6 * HOUR,
        "coversStation": False,
        "isAboutWater": True,
        **more,
    }


@pytest.fixture
def ireland(service: FakeService) -> FakeService:
    """The service with one Irish station and who warns there."""
    service.series("opw", "14029", "level", 1.2, 1.3)
    service.know("/v2/sources", {"sources": [described(**MET_EIREANN)]})
    service.know("/v2/coverage", {"areas": []})
    service.warnings = {"14029": []}
    return service


async def _pass(hass: HomeAssistant, freezer: FrozenDateTimeFactory, **time: float) -> None:
    freezer.tick(timedelta(**time))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


async def _add_station(hass: HomeAssistant) -> MockConfigEntry:
    entry = shared_entry(hass, graiguenamanagh())
    await set_up(hass, entry)
    return entry


def _state(hass: HomeAssistant, entity_id: str) -> State:
    state = hass.states.get(entity_id)
    assert state is not None
    return state


async def test_a_warning_is_shown_in_its_issuers_words(
    hass: HomeAssistant, ireland: FakeService
) -> None:
    ireland.warnings["14029"] = [warning(starts=NOW + HOUR)]
    await _add_station(hass)
    shown = _state(hass, WARNING)
    assert shown.state == "on"
    assert shown.attributes["headline"] == "Rain warning for Kilkenny"
    assert shown.attributes["issued_by"] == "Met Éireann"
    assert shown.attributes["issuer_page"] == "https://www.met.ie/warnings"
    assert shown.attributes["watches"] == "rivers"
    assert shown.attributes["attribution"] == "Copyright Met Éireann"
    assert shown.attributes["latitude"] == 52.54
    (given,) = shown.attributes["warnings"]
    assert given == {
        "headline": "Rain warning for Kilkenny",
        "text": "Heavy rain, with river flooding.",
        "grade": "middle",
        "language": "en",
        "place": "Kilkenny",
        "issued": datetime.fromisoformat("2026-10-19T17:30:00+00:00"),
        "starts": datetime.fromisoformat("2026-10-19T19:30:00+00:00"),
        "ends": datetime.fromisoformat("2026-10-20T00:30:00+00:00"),
        "covers_station": False,
        "about_water": True,
    }
    assert _state(hass, GRADE).state == "middle"


PORTUGUESE = {
    "language": "pt",
    "headline": "Chuvas intensas",
    "text": "Risco de alagamentos.",
    "place": "Rio Grande do Sul",
}


async def test_a_warning_in_another_language_is_shown_translated(
    hass: HomeAssistant, ireland: FakeService
) -> None:
    translation = {"language": "en", "headline": "Heavy rain", "text": "Risk of flooding."}
    ireland.warnings["14029"] = [warning(**PORTUGUESE, translation=translation)]
    await _add_station(hass)
    shown = _state(hass, WARNING)
    assert shown.attributes["headline"] == "Heavy rain"
    (given,) = shown.attributes["warnings"]
    assert (given["headline"], given["text"]) == ("Heavy rain", "Risk of flooding.")
    assert (given["language"], given["place"]) == ("pt", "Rio Grande do Sul")
    assert given["translated"] == ["headline", "text"]
    assert given["translated_into"] == "en"


async def test_a_part_with_no_translation_keeps_its_issuers_words(
    hass: HomeAssistant, ireland: FakeService
) -> None:
    translation = {"language": "en", "headline": "Heavy rain"}
    ireland.warnings["14029"] = [warning(**PORTUGUESE, translation=translation)]
    await _add_station(hass)
    (given,) = _state(hass, WARNING).attributes["warnings"]
    assert (given["headline"], given["text"]) == ("Heavy rain", "Risco de alagamentos.")
    assert given["translated"] == ["headline"]


@pytest.mark.parametrize(
    "odd", ["Heavy rain", {"headline": "Heavy rain"}, {"language": "en", "text": 1}, None]
)
def test_an_odd_translation_does_not_cost_the_warning(odd: Any) -> None:
    station = {"isKnown": True, "warnings": [warning(**PORTUGUESE, translation=odd)]}
    parsed = parse_warnings(station)
    assert parsed is not None
    assert (parsed[0].shown_headline, parsed[0].translation) == ("Chuvas intensas", None)


async def test_one_request_asks_about_every_station_with_an_issuer(
    hass: HomeAssistant, ireland: FakeService
) -> None:
    hass.config.language = "ga"
    ireland.series("opw", "15006", "level", 0.4)
    ireland.series("sepa", "1", "level", 0.4)
    nowhere = stored_station("opw", "2", "Nowhere", latitude=None, longitude=None)
    ireland.series("opw", "2", "level", 0.4)
    ireland.warnings["15006"] = []
    entry = shared_entry(
        hass,
        graiguenamanagh(),
        stored_station("sepa", "1", "Tay"),
        stored_station("opw", "15006", "Dinin"),
        nowhere,
    )
    await set_up(hass, entry)
    assert ireland.warning_questions == [
        {
            "stations": [
                {"source": "opw", "id": "14029", "lat": 52.54, "lon": -6.95},
                {"source": "opw", "id": "15006", "lat": 51.4, "lon": -0.3},
            ],
            "language": "ga",
            "translates": True,
        }
    ]
    # Nobody the service may read warns there
    assert hass.states.get("binary_sensor.tay_official_warning") is None


async def test_none_in_force_is_off_and_not_known_is_unknown(
    hass: HomeAssistant, ireland: FakeService, freezer: FrozenDateTimeFactory
) -> None:
    await _add_station(hass)
    assert _state(hass, WARNING).state == "off"
    assert _state(hass, WARNING).attributes["warnings"] == []
    assert _state(hass, GRADE).state == "none"
    ireland.warnings["14029"] = None
    await _pass(hass, freezer, minutes=16)
    assert _state(hass, WARNING).state == "off"
    ireland.reads_warnings = False
    for _ in range(4):
        await _pass(hass, freezer, minutes=16)
    # Nobody could tell for an hour
    assert _state(hass, WARNING).state == "unknown"
    assert _state(hass, GRADE).state == "unknown"
    ireland.reads_warnings = True
    ireland.warnings["14029"] = [warning(grade="highest", ends=NOW + 48 * HOUR)]
    await _pass(hass, freezer, minutes=16)
    assert _state(hass, WARNING).state == "on"
    assert _state(hass, GRADE).state == "highest"


async def test_a_warning_goes_the_moment_it_ends(
    hass: HomeAssistant, ireland: FakeService, freezer: FrozenDateTimeFactory
) -> None:
    ireland.warnings["14029"] = [
        warning("First", grade="highest", ends=NOW + 300),
        warning("Second", ends=NOW + 600),
    ]
    await _add_station(hass)
    assert _state(hass, WARNING).attributes["headline"] == "First"
    await _pass(hass, freezer, seconds=301)
    assert _state(hass, WARNING).attributes["headline"] == "Second"
    await _pass(hass, freezer, seconds=300)
    assert _state(hass, WARNING).state == "off"
    assert len(ireland.warning_questions) == 1


async def test_the_most_serious_is_first_and_one_for_the_station_before_an_area(
    hass: HomeAssistant, ireland: FakeService
) -> None:
    ireland.warnings["14029"] = [
        warning("County", grade="middle"),
        warning("Station", grade="middle", coversStation=True),
        warning("Later", grade="lowest", ends=None),
        warning("Severe", grade="highest"),
    ]
    await _add_station(hass)
    order = [each["headline"] for each in _state(hass, WARNING).attributes["warnings"]]
    assert order == ["Severe", "Station", "County", "Later"]


async def test_a_warning_of_wind_is_listed_and_turns_nothing_on(
    hass: HomeAssistant, ireland: FakeService
) -> None:
    ireland.warnings["14029"] = [warning("Wind", isAboutWater=False)]
    await _add_station(hass)
    shown = _state(hass, WARNING)
    assert shown.state == "off"
    assert "headline" not in shown.attributes
    assert [each["about_water"] for each in shown.attributes["warnings"]] == [False]
    assert _state(hass, GRADE).state == "none"


async def test_what_the_service_had_no_time_for_is_asked_again_at_once(
    hass: HomeAssistant, ireland: FakeService
) -> None:
    ireland.puts_off_warnings = {"14029"}
    await _add_station(hass)
    assert len(ireland.warning_questions) == 2
    assert _state(hass, WARNING).state == "off"


async def test_a_station_past_the_number_a_home_may_have_is_not_asked_about(
    hass: HomeAssistant, ireland: FakeService
) -> None:
    ireland.max_stations = 1
    ireland.series("opw", "15006", "level", 0.4)
    entry = shared_entry(hass, graiguenamanagh(), stored_station("opw", "15006", "Dinin"))
    hass.config_entries.async_update_entry(entry, data={**entry.data, "kept_stations": 0})
    await set_up(hass, entry)
    assert [station["id"] for station in ireland.warning_questions[0]["stations"]] == ["14029"]
    assert _state(hass, "binary_sensor.dinin_official_warning").state == "unknown"


async def test_a_warning_stays_while_the_entry_loads_again(
    hass: HomeAssistant, ireland: FakeService
) -> None:
    ireland.warnings["14029"] = [warning()]
    entry = await _add_station(hass)
    ireland.reads_warnings = False
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert _state(hass, WARNING).state == "on"


async def test_a_silent_gauge_still_shows_a_warning(
    hass: HomeAssistant, ireland: FakeService, freezer: FrozenDateTimeFactory
) -> None:
    ireland.warnings["14029"] = [warning(ends=None)]
    await _add_station(hass)
    ireland.statuses[LEVEL] = 502
    await _pass(hass, freezer, hours=5)
    assert _state(hass, WARNING).state == "on"


async def test_entities_come_once_the_service_names_an_issuer(
    hass: HomeAssistant, ireland: FakeService, freezer: FrozenDateTimeFactory
) -> None:
    ireland.know("/v2/sources", {"sources": [described(by="Met Éireann", page="https://met.ie")]})
    await _add_station(hass)
    # Only a page to link to is known
    assert hass.states.get(WARNING) is None
    assert ireland.warning_questions == []
    ireland.know("/v2/sources", {"sources": [described(**MET_EIREANN)]})
    await _pass(hass, freezer, hours=25)
    assert _state(hass, WARNING).state == "off"
    await _pass(hass, freezer, minutes=16)
    registry = er.async_get(hass)
    assert registry.async_get_entity_id(
        "binary_sensor", "water_levels", "water_levels_14029_official_warning"
    )


async def test_who_warns_is_known_at_a_start_without_a_connection(
    hass: HomeAssistant, ireland: FakeService, hass_storage: dict[str, Any]
) -> None:
    await _add_station(hass)
    kept = hass_storage[STORAGE_KEY]["data"]["countries"]
    assert kept[0]["issuer"]["name"] == "Met Éireann"


async def test_countries_kept_by_an_earlier_version_are_read_again(
    hass: HomeAssistant, ireland: FakeService, hass_storage: dict[str, Any]
) -> None:
    earlier = {"code": "opw", "country": "IE"}
    hass_storage[STORAGE_KEY] = {
        "version": 1,
        "minor_version": 1,
        "key": STORAGE_KEY,
        "data": {"read": "2026-10-19T18:00:00+00:00", "countries": [earlier]},
    }
    await _add_station(hass)
    assert _state(hass, WARNING).state == "off"


async def test_who_warns_of_the_rivers_is_said_where_the_issuer_does_not(
    hass: HomeAssistant, ireland: FakeService
) -> None:
    rivers = {"by": "The county", "page": "https://county.example"}
    rain = {"by": "Weather", "page": "https://rain.example", "feed": "rain", "rainOnly": True}
    ireland.know("/v2/sources", {"sources": [described(**rain, rivers=rivers)]})
    await _add_station(hass)
    attributes = _state(hass, GRADE).attributes
    assert attributes["watches"] == "rain"
    assert attributes["rivers_warned_by"] == "The county"
    assert attributes["rivers_page"] == "https://county.example"


def test_an_issuer_of_the_larger_rivers_says_so() -> None:
    picked = {"by": "Vigicrues", "page": "https://v.example", "largeRiversOnly": True}
    assert parse_issuer({"picked": picked}) == Issuer(
        "Vigicrues", "https://v.example", "Vigicrues", "larger_rivers"
    )


@pytest.mark.parametrize(
    "odd", [{"grade": "purple"}, {"ends": "tomorrow"}, {"headline": None, "ends": 1e30}]
)
def test_a_warning_that_cannot_be_read_is_never_none_in_force(odd: dict[str, Any]) -> None:
    station = {"isKnown": True, "warnings": [warning(), warning(**odd)]}
    assert parse_warnings(station) is None


async def test_a_station_the_service_reads_nobody_for_is_not_known(
    hass: HomeAssistant, ireland: FakeService
) -> None:
    ireland.warnings = {}
    await _add_station(hass)
    assert _state(hass, WARNING).state == "unknown"


async def test_an_answer_of_another_length_is_not_believed(
    hass: HomeAssistant, ireland: FakeService
) -> None:
    ireland.forgets_a_station = True
    await _add_station(hass)
    assert "14029" not in hass.data[DATA_CHECKED]
    assert _state(hass, WARNING).state == "unknown"


async def test_diagnostics_say_who_warns_and_what_is_in_force(
    hass: HomeAssistant, ireland: FakeService
) -> None:
    ireland.warnings["14029"] = [warning()]
    entry = await _add_station(hass)
    told = (await async_get_config_entry_diagnostics(hass, entry))["official_warnings"]["14029"]
    assert told["issuer"] == "Met Éireann"
    assert [each["headline"] for each in told["in_force"]] == ["Rain warning for Kilkenny"]
    hass.data[DATA_CHECKED].clear()
    told = (await async_get_config_entry_diagnostics(hass, entry))["official_warnings"]["14029"]
    assert told["in_force"] is None


async def test_a_start_does_not_wait_while_the_countries_are_asked_for(
    hass: HomeAssistant, ireland: FakeService
) -> None:
    catalogue = async_get_catalogue(hass)
    await catalogue.async_load()
    async with catalogue._lock, asyncio.timeout(1):
        await catalogue.async_load()
