"""Tests for the Waterlevel.ie config flow."""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

import aiohttp
from homeassistant import config_entries
from homeassistant.config_entries import ConfigSubentry
from homeassistant.const import CONF_LOCATION, CONF_RADIUS
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.water_levels.api import WaterlevelError
from custom_components.water_levels.config_flow import WaterlevelConfigFlow, normalize_station
from custom_components.water_levels.const import (
    DOMAIN,
    EA_LATEST_URL,
    EA_STATION_URL,
    EA_STATIONS_URL,
    GEOJSON_URL,
    NVE_URL,
    SENSOR_TYPES,
)
from custom_components.water_levels.countries.norway.coordinator import NorwayProvider
from custom_components.water_levels.country import COUNTRY_PROVIDERS
from custom_components.water_levels.country_map import COUNTRY_MAP_URL
from custom_components.water_levels.search import start_location

from .fake_country import STATIONS, FakeProvider, country_entry
from .test_england import LEVEL, MEASURES, SCALE, _entry, _reading, station_json
from .test_norway import OBSERVATIONS as NVE_OBSERVATIONS, SERIES as NVE_SERIES
from .test_sepa import LOCATION as SEPA_LOCATION, STATIONS as SEPA_STATIONS, _url as sepa_url

pytestmark = pytest.mark.usefixtures("mock_setup_entry")

GROUP_LIST_HTML = """
<a href="/group/7/">River Barrow - Water Levels</a>
<a href="/group/3/">River Shannon</a>
"""
GROUP_7_HTML = """
<a href="/0000014029/">Graiguenamanagh</a>
<a href="/0000014019/">Levitstown</a>
"""
STATION_PAGE_HTML = """
<h1>Sensors on Station 14029 Graiguenamanagh Upper</h1>
<a href="/0000014029/0001/week/">Level</a>
<a href="/0000014029/0002/day/">Temp</a>
"""
SUMMARY_CSV = "Datetime,Value,Min,Mean,Max\n2026-10-18,,1.1,1.2,1.3\n"
GEOJSON = {
    "features": [
        {"properties": {"ref": "0000014029"}, "geometry": {"coordinates": [-6.95, 52.54]}},
    ]
}


def _mock_station(aioclient_mock: AiohttpClientMocker, station: str = "14029") -> None:
    padded = station.zfill(10)
    aioclient_mock.get(f"https://waterlevel.ie/{padded}/", text=STATION_PAGE_HTML)
    aioclient_mock.get(
        f"https://waterlevel.ie/{padded}/0001/summary/download/data.csv", text=SUMMARY_CSV
    )
    aioclient_mock.get(GEOJSON_URL, json=GEOJSON)
    # No flow data for this station
    aioclient_mock.get(
        f"https://waterlevel.ie/hydro-data/data/internet/stations/0/{station}/Q/week.json",
        status=404,
    )


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("14029", "14029"),
        (" 0000014029 ", "14029"),
        ("1234", "01234"),
        ("https://waterlevel.ie/0000014029/", "14029"),
        ("https://waterlevel.ie/0000014029/0001/", "14029"),
        ("abc", None),
        ("0", None),
        ("", None),
    ],
)
def test_normalize_station(raw: str, expected: str | None) -> None:
    assert normalize_station(raw) == expected


def _irish_entry(hass: HomeAssistant, *stations: str) -> MockConfigEntry:
    """An Ireland entry that already holds the given stations."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Ireland",
        unique_id="country_opw",
        data={"entry_kind": "country", "source": "opw"},
        subentries_data=[
            {
                "data": {"station": ref, "station_name": ref},
                "subentry_type": "station",
                "title": ref,
                "unique_id": f"opw_{ref}",
            }
            for ref in stations
        ],
    )
    entry.add_to_hass(hass)
    return entry


def _added(result: dict[str, Any]) -> ConfigSubentry:
    """The one station a finished flow created with its country entry."""
    (subentry,) = result["result"].subentries.values()
    return subentry


async def _start(hass: HomeAssistant, country: str) -> dict[str, Any]:
    """Pick a country and read about its data, up to the step that follows."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"country": country})
    assert result["step_id"] == "country_intro"
    return await hass.config_entries.flow.async_configure(result["flow_id"], {})


async def _start_ireland(hass: HomeAssistant, how: str) -> dict[str, Any]:
    result = await _start(hass, "opw")
    return await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": how})


async def test_menu(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.MENU
    # The map first: it needs no country
    assert result["menu_options"] == ["anywhere", "country"]


async def test_the_country_list_names_every_country(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    options = result["data_schema"].schema["country"].config["options"]
    assert options == [
        {"value": "ea", "label": "England"},
        {"value": "opw", "label": "Ireland"},
        {"value": "sepa", "label": "Scotland"},
    ]


async def test_ireland_offers_the_ways_to_find_a_station(hass: HomeAssistant) -> None:
    result = await _start(hass, "opw")
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "ireland"
    assert result["menu_options"] == ["country_location", "river", "station_number"]


async def test_station_number_creates_the_country_and_its_station(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_station(aioclient_mock)
    result = await _start_ireland(hass, "station_number")
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "station_number"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"station": "https://waterlevel.ie/0000014029/"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Ireland"
    assert result["data"] == {"entry_kind": "country", "source": "opw"}
    assert result["result"].unique_id == "country_opw"
    station = _added(result)
    assert station.title == "Graiguenamanagh Upper"
    assert station.unique_id == "opw_14029"
    assert station.data == {
        "station": "14029",
        "station_name": "Graiguenamanagh Upper",
        "available_sensors": [
            "0001",
            "0002",
            "0001_daily_mean",
            "0001_daily_min",
            "0001_daily_max",
        ],
        "latitude": 52.54,
        "longitude": -6.95,
        "sensors_version": 1,
    }


async def test_a_second_irish_station_joins_the_ireland_entry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    entry = _irish_entry(hass, "14019")
    _mock_station(aioclient_mock)
    result = await _start_ireland(hass, "station_number")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"station": "14029"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "stations_added"
    assert [sub.unique_id for sub in entry.subentries.values()] == ["opw_14019", "opw_14029"]


async def test_station_number_invalid_then_valid(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_station(aioclient_mock)
    result = await _start_ireland(hass, "station_number")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"station": "graig"})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "station_number"
    assert result["errors"] == {"station": "invalid_station"}
    assert result["description_placeholders"]["stations_url"]

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"station": "14029"})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_station_number_not_found(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get("https://waterlevel.ie/0000099999/", status=404)
    for sensor in SENSOR_TYPES:
        aioclient_mock.get(f"https://waterlevel.ie/data/day/99999_{sensor}.csv", status=404)
    result = await _start_ireland(hass, "station_number")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"station": "99999"})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "station_number"
    assert result["errors"] == {"station": "station_not_found"}


async def test_station_number_already_configured(hass: HomeAssistant) -> None:
    _irish_entry(hass, "14029")
    result = await _start_ireland(hass, "station_number")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"station": "0000014029"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_browse_by_river(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.get("https://waterlevel.ie/group/list/", text=GROUP_LIST_HTML)
    aioclient_mock.get("https://waterlevel.ie/group/7/", text=GROUP_7_HTML)
    _mock_station(aioclient_mock)
    # Levitstown is already added, so it should not be offered
    _irish_entry(hass, "14019")

    result = await _start_ireland(hass, "river")
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "river"
    options = result["data_schema"].schema["group"].config["options"]
    assert options == [
        {"value": "7", "label": "River Barrow"},
        {"value": "3", "label": "River Shannon"},
    ]

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"group": "7"})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "select_station"
    assert result["description_placeholders"] == {"river_name": "River Barrow"}
    options = result["data_schema"].schema["station"].config["options"]
    assert options == [{"value": "14029", "label": "Graiguenamanagh (14029)"}]

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"station": "14029"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "stations_added"
    # The river picker's name wins over the station page title
    entry = hass.config_entries.async_entry_for_domain_unique_id(DOMAIN, "country_opw")
    assert [sub.title for sub in entry.subentries.values()] == ["14019", "Graiguenamanagh"]


async def test_river_list_unreachable_aborts(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get("https://waterlevel.ie/group/list/", exc=aiohttp.ClientError())
    result = await _start_ireland(hass, "river")
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "cannot_load_rivers"


async def test_river_stations_unreachable_shows_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get("https://waterlevel.ie/group/list/", text=GROUP_LIST_HTML)
    aioclient_mock.get("https://waterlevel.ie/group/7/", exc=TimeoutError())
    result = await _start_ireland(hass, "river")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"group": "7"})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "river"
    assert result["errors"] == {"base": "cannot_connect"}


async def test_river_with_no_new_stations(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get("https://waterlevel.ie/group/list/", text=GROUP_LIST_HTML)
    aioclient_mock.get("https://waterlevel.ie/group/3/", text="<p>nothing</p>")
    result = await _start_ireland(hass, "river")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"group": "3"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"group": "no_stations"}


async def test_river_station_that_cannot_be_read_stays_on_the_step(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get("https://waterlevel.ie/group/list/", text=GROUP_LIST_HTML)
    aioclient_mock.get("https://waterlevel.ie/group/7/", text=GROUP_7_HTML)
    aioclient_mock.get("https://waterlevel.ie/0000014029/", exc=aiohttp.ClientError())
    for sensor in SENSOR_TYPES:
        aioclient_mock.get(
            f"https://waterlevel.ie/data/day/14029_{sensor}.csv", exc=aiohttp.ClientError()
        )
    result = await _start_ireland(hass, "river")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"group": "7"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"station": "14029"})
    assert result["step_id"] == "select_station"
    assert result["errors"] == {"base": "cannot_connect"}


async def test_station_number_cannot_connect(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get("https://waterlevel.ie/0000014029/", exc=aiohttp.ClientError())
    for sensor in SENSOR_TYPES:
        aioclient_mock.get(
            f"https://waterlevel.ie/data/day/14029_{sensor}.csv", exc=aiohttp.ClientError()
        )
    result = await _start_ireland(hass, "station_number")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"station": "14029"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


def _latest_station(station: str, name: str, lon: float, lat: float) -> dict:
    return {
        "properties": {
            "station_ref": station.zfill(10),
            "station_name": name,
            "sensor_ref": "0001",
            "datetime": "2026-10-19T18:15:00Z",
            "value": "0.5",
        },
        "geometry": {"type": "Point", "coordinates": [lon, lat]},
    }


LATEST_STATIONS = {
    "features": [
        # About 2 km and 11 km from the test home location, and one far away in Donegal
        _latest_station("14029", "Graiguenamanagh", -6.95, 52.54),
        _latest_station("14019", "Levitstown", -6.95, 52.45),
        _latest_station("01041", "Sandy Mills", -7.575758, 54.838318),
    ]
}


async def test_irish_map_search_lists_closest_first(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    hass.config.latitude, hass.config.longitude = 52.55, -6.97
    aioclient_mock.get("https://waterlevel.ie/geojson/latest/", json=LATEST_STATIONS)
    _mock_station(aioclient_mock)
    # Already added, so not listed
    _irish_entry(hass, "01041")

    result = await _start_ireland(hass, "country_location")
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "country_location"
    location = next(key for key in result["data_schema"].schema if key == "location")
    assert location.default() == {"latitude": 52.55, "longitude": -6.97, "radius": 15000}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"location": {"latitude": 52.55, "longitude": -6.97, "radius": 500000}},
    )
    assert result["step_id"] == "country_stations"
    options = result["data_schema"].schema["stations"].config["options"]
    assert [o["value"] for o in options] == ["14029", "14019"]
    assert options[0]["label"] == "Graiguenamanagh (14029), 1.8 km"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["14029"]}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "stations_added"


async def test_irish_map_search_cannot_connect(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get("https://waterlevel.ie/geojson/latest/", exc=aiohttp.ClientError())
    result = await _start_ireland(hass, "country_location")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"location": {"latitude": 52.55, "longitude": -6.97, "radius": 15000}},
    )
    assert result["step_id"] == "country_location"
    assert result["errors"] == {"base": "country_unreachable"}


# --- England (Environment Agency) --------------------------------------------------------

LOCATION = {CONF_LOCATION: {"latitude": 51.415, "longitude": -0.309, CONF_RADIUS: 5000}}


def _mock_ea_latest(aioclient_mock: AiohttpClientMocker, *measures: str) -> None:
    """The latest-readings feed, with a reading for each measure (the level by default)."""
    items = [_reading(measure, 1.0) for measure in measures or (LEVEL,)]
    aioclient_mock.get(EA_LATEST_URL.split("?")[0], json={"items": items})


async def _start_england(hass: HomeAssistant) -> str:
    result = await _start(hass, "ea")
    assert result["step_id"] == "country_location"
    return result["flow_id"]


async def test_england_flow_creates_the_country_and_its_station(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    far = station_json(stationReference="FAR", label="Far away", lat=51.9)
    aioclient_mock.get(EA_STATIONS_URL, json={"items": [station_json(), far]})
    aioclient_mock.get(EA_STATION_URL.format(ref="3400TH"), json={"items": station_json()})
    _mock_ea_latest(aioclient_mock)
    flow_id = await _start_england(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, LOCATION)
    assert result["step_id"] == "country_stations"
    # The station outside the radius is not listed
    options = result["data_schema"].schema["stations"].config["options"]
    assert [o["value"] for o in options] == ["3400TH"]
    assert "River Thames" in options[0]["label"]

    result = await hass.config_entries.flow.async_configure(flow_id, {"stations": ["3400TH"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "England"
    assert result["data"] == {"entry_kind": "country", "source": "ea"}
    station = _added(result)
    assert station.title == "Kingston, River Thames"
    assert station.unique_id == "ea_3400TH"
    # The test station also has a downstream level measure
    assert station.data["available_sensors"] == ["0001", "discharge", "downstream_water_level"]
    assert station.data["extra_measures"] == {
        "downstream_water_level": "3400TH-level-downstage-i-15_min-mASD"
    }
    assert station.data["level_measure"] == LEVEL
    assert station.data["station_info"]["levels"] == SCALE


async def test_england_flow_without_flow_or_catchment(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    plain = station_json(measures=MEASURES[:2], catchmentName=None, riverName=None)
    aioclient_mock.get(EA_STATIONS_URL, json={"items": [plain]})
    aioclient_mock.get(EA_STATION_URL.format(ref="3400TH"), json={"items": plain})
    _mock_ea_latest(aioclient_mock)
    flow_id = await _start_england(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, LOCATION)
    result = await hass.config_entries.flow.async_configure(flow_id, {"stations": ["3400TH"]})
    station = _added(result)
    assert station.title == "Kingston"
    assert station.data["available_sensors"] == ["0001"]
    assert station.data["station_info"]["details"] == {"status": "active"}


async def test_england_flow_skips_a_station_from_before_country_entries(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    # An entry of its own, as every station was: starting the flow moves it under England
    old = _entry(hass)
    aioclient_mock.get(EA_STATIONS_URL, json={"items": [station_json()]})
    flow_id = await _start_england(hass)
    assert old.unique_id == "country_ea"
    result = await hass.config_entries.flow.async_configure(flow_id, LOCATION)
    assert result["step_id"] == "country_location"
    assert result["errors"] == {"base": "no_nearby_stations"}


async def test_england_flow_cannot_connect(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(EA_STATIONS_URL, exc=aiohttp.ClientError("down"))
    flow_id = await _start_england(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, LOCATION)
    assert result["errors"] == {"base": "country_unreachable"}


@pytest.mark.parametrize(
    ("kwargs", "errors"),
    [
        ({"status": 404}, {"base": "station_no_data"}),
        ({"exc": aiohttp.ClientError("down")}, {"base": "country_unreachable"}),
    ],
)
async def test_england_station_errors_stay_on_the_step(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    kwargs: dict[str, Any],
    errors: dict[str, str],
) -> None:
    aioclient_mock.get(EA_STATIONS_URL, json={"items": [station_json()]})
    aioclient_mock.get(EA_STATION_URL.format(ref="3400TH"), **kwargs)
    _mock_ea_latest(aioclient_mock)
    flow_id = await _start_england(hass)
    await hass.config_entries.flow.async_configure(flow_id, LOCATION)
    result = await hass.config_entries.flow.async_configure(flow_id, {"stations": ["3400TH"]})
    assert result["step_id"] == "country_stations"
    assert result["errors"] == errors


async def test_england_station_that_has_stopped_reporting_is_refused(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(EA_STATIONS_URL, json={"items": [station_json()]})
    aioclient_mock.get(EA_STATION_URL.format(ref="3400TH"), json={"items": station_json()})
    _mock_ea_latest(aioclient_mock, "SOME-OTHER-MEASURE")
    flow_id = await _start_england(hass)
    await hass.config_entries.flow.async_configure(flow_id, LOCATION)
    result = await hass.config_entries.flow.async_configure(flow_id, {"stations": ["3400TH"]})
    assert result["step_id"] == "country_stations"
    assert result["errors"] == {"base": "station_no_data"}


async def test_england_station_with_a_lone_measure_object_is_added(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    # The single-station endpoint sends one measure as an object, not a list
    lone = station_json(measures=MEASURES[1])
    aioclient_mock.get(EA_STATIONS_URL, json={"items": [lone]})
    aioclient_mock.get(EA_STATION_URL.format(ref="3400TH"), json={"items": lone})
    _mock_ea_latest(aioclient_mock)
    flow_id = await _start_england(hass)
    await hass.config_entries.flow.async_configure(flow_id, LOCATION)
    result = await hass.config_entries.flow.async_configure(flow_id, {"stations": ["3400TH"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert _added(result).data["level_measure"] == LEVEL


# --- Scotland (SEPA) ---------------------------------------------------------------------


async def _start_scotland(hass: HomeAssistant) -> str:
    result = await _start(hass, "sepa")
    # SEPA's daily limit gets a step of its own before the search
    assert result["step_id"] == "scotland"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["step_id"] == "country_location"
    return result["flow_id"]


async def test_scotland_flow_creates_the_country_and_its_station(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(sepa_url("getStationList"), json=SEPA_STATIONS)
    flow_id = await _start_scotland(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, SEPA_LOCATION)
    assert result["step_id"] == "country_stations"
    options = result["data_schema"].schema["stations"].config["options"]
    assert [o["value"] for o in options] == ["234253"]
    assert "Helmsdale" in options[0]["label"]

    aioclient_mock.clear_requests()
    aioclient_mock.get(
        sepa_url("getTimeseriesList"), json=[["ts_id", "station_no"], ["57759010", "234253"]]
    )
    result = await hass.config_entries.flow.async_configure(flow_id, {"stations": ["234253"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Scotland"
    assert result["data"] == {"entry_kind": "country", "source": "sepa"}
    station = _added(result)
    assert station.unique_id == "sepa_234253"
    assert station.data["station_name"] == "Kilphedir"
    assert station.data["level_ts"] == "57759010"


async def _add_scottish_station(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, **rain: Any
) -> Any:
    """Add Kilphedir, with the given answer to the rain gauge lookup."""
    aioclient_mock.get(sepa_url("getStationList"), json=SEPA_STATIONS)
    flow_id = await _start_scotland(hass)
    await hass.config_entries.flow.async_configure(flow_id, SEPA_LOCATION)

    aioclient_mock.clear_requests()
    levels = [["ts_id", "station_no"], ["57759010", "234253"]]
    aioclient_mock.get(sepa_url("getTimeseriesList") + "&parametertype_name=S", json=levels)
    aioclient_mock.get(sepa_url("getTimeseriesList") + "&parametertype_name=Q", json=[["ts_id"]])
    aioclient_mock.get(sepa_url("getTimeseriesList") + "&parametertype_name=Precip", **rain)
    result = await hass.config_entries.flow.async_configure(flow_id, {"stations": ["234253"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    return _added(result)


async def test_scotland_flow_adds_the_rain_gauge_a_station_has(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    rain = [["ts_id", "station_no"], ["52454010", "234253"]]
    station = await _add_scottish_station(hass, aioclient_mock, json=rain)
    assert station.data["rain_ts"] == "52454010"
    assert station.data["available_sensors"] == ["0001", "rainfall"]


async def test_scotland_flow_survives_a_rain_gauge_lookup_failure(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    station = await _add_scottish_station(hass, aioclient_mock, status=500)
    assert station.data["rain_ts"] is None
    assert station.data["available_sensors"] == ["0001"]


async def test_scotland_flow_skips_configured_stations(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    from .test_sepa import _entry as sepa_entry

    sepa_entry(hass)
    aioclient_mock.get(sepa_url("getStationList"), json=SEPA_STATIONS)
    flow_id = await _start_scotland(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, SEPA_LOCATION)
    # SEPA lists every station, so the nearest one left comes from the same request
    assert result["errors"] == {"base": "nearest_station"}
    assert result["description_placeholders"]["nearest"] == "Far away, Annan"


@pytest.mark.parametrize(
    ("kwargs", "errors"),
    [
        ({"json": [["ts_id", "station_no"]]}, {"base": "station_no_data"}),
        ({"exc": aiohttp.ClientError("down")}, {"base": "country_unreachable"}),
    ],
)
async def test_scotland_station_errors_stay_on_the_step(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    kwargs: dict[str, Any],
    errors: dict[str, str],
) -> None:
    aioclient_mock.get(sepa_url("getStationList"), json=SEPA_STATIONS)
    flow_id = await _start_scotland(hass)
    await hass.config_entries.flow.async_configure(flow_id, SEPA_LOCATION)
    aioclient_mock.get(sepa_url("getTimeseriesList"), **kwargs)
    result = await hass.config_entries.flow.async_configure(flow_id, {"stations": ["234253"]})
    assert result["step_id"] == "country_stations"
    assert result["errors"] == errors


# --- The map: every country the circle reaches, from one location ------------------------

# The middle of the Irish Sea, with a radius that reaches stations in all three countries
EVERYWHERE = {CONF_LOCATION: {"latitude": 53.5, "longitude": -4.5, CONF_RADIUS: 800000}}


def _mock_all_countries(aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.get("https://waterlevel.ie/geojson/latest/", json=LATEST_STATIONS)
    aioclient_mock.get(EA_STATIONS_URL, json={"items": [station_json()]})
    aioclient_mock.get(sepa_url("getStationList"), json=SEPA_STATIONS)


async def _start_anywhere(hass: HomeAssistant) -> str:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "anywhere"}
    )
    assert result["step_id"] == "anywhere"
    # The map can't be shaded, so the step names the countries it searches
    assert result["description_placeholders"]["country_map"] == COUNTRY_MAP_URL
    countries = result["description_placeholders"]["countries"].split(", ")
    assert {"England", "Ireland", "Scotland"} <= set(countries)
    assert countries == sorted(countries)
    return result["flow_id"]


async def test_anywhere_lists_every_country_closest_first(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_all_countries(aioclient_mock)
    flow_id = await _start_anywhere(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    assert result["step_id"] == "anywhere_station"
    options = result["data_schema"].schema["station"].config["options"]
    values = [option["value"] for option in options]
    assert {value.split(":")[0] for value in values} == {"opw", "ea", "sepa"}
    # Each label names its country
    labels = {option["value"].split(":")[0]: option["label"] for option in options}
    assert labels["opw"].endswith("Ireland")
    assert labels["ea"].endswith("England")
    assert labels["sepa"].endswith("Scotland")
    # Closest first
    distances = [float(option["label"].split(", ")[-2].removesuffix(" km")) for option in options]
    assert distances == sorted(distances)


async def test_anywhere_asks_only_the_countries_the_circle_reaches(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    # Kilkenny, 20 km: only waterlevel.ie is mocked, so asking another country would fail
    aioclient_mock.get("https://waterlevel.ie/geojson/latest/", json=LATEST_STATIONS)
    flow_id = await _start_anywhere(hass)
    near = {CONF_LOCATION: {"latitude": 52.55, "longitude": -6.97, CONF_RADIUS: 20000}}
    result = await hass.config_entries.flow.async_configure(flow_id, near)
    options = result["data_schema"].schema["station"].config["options"]
    assert [option["value"] for option in options] == ["opw:14029", "opw:14019"]
    assert aioclient_mock.call_count == 1


async def test_anywhere_far_from_every_country(hass: HomeAssistant) -> None:
    flow_id = await _start_anywhere(hass)
    far = {CONF_LOCATION: {"latitude": 0.0, "longitude": 0.0, CONF_RADIUS: 1000}}
    result = await hass.config_entries.flow.async_configure(flow_id, far)
    assert result["errors"] == {"base": "no_nearby_stations"}


async def test_anywhere_creates_an_irish_entry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_all_countries(aioclient_mock)
    _mock_station(aioclient_mock)
    flow_id = await _start_anywhere(hass)
    await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "opw:14029"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Ireland"
    assert _added(result).unique_id == "opw_14029"
    # The map gave the station's name
    assert _added(result).title == "Graiguenamanagh"


async def test_anywhere_creates_an_english_entry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_all_countries(aioclient_mock)
    aioclient_mock.get(EA_STATION_URL.format(ref="3400TH"), json={"items": station_json()})
    _mock_ea_latest(aioclient_mock)
    flow_id = await _start_anywhere(hass)
    await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "ea:3400TH"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == "country_ea"
    assert _added(result).unique_id == "ea_3400TH"


async def test_anywhere_creates_a_scottish_entry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_all_countries(aioclient_mock)
    flow_id = await _start_anywhere(hass)
    await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    aioclient_mock.get(
        sepa_url("getTimeseriesList"), json=[["ts_id", "station_no"], ["57759010", "234253"]]
    )
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "sepa:234253"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == "country_sepa"
    assert _added(result).unique_id == "sepa_234253"


async def test_anywhere_skips_a_country_that_is_down(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get("https://waterlevel.ie/geojson/latest/", exc=aiohttp.ClientError("down"))
    aioclient_mock.get(EA_STATIONS_URL, json={"items": [station_json()]})
    aioclient_mock.get(sepa_url("getStationList"), json=SEPA_STATIONS)
    flow_id = await _start_anywhere(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    options = result["data_schema"].schema["station"].config["options"]
    assert {option["value"].split(":")[0] for option in options} == {"ea", "sepa"}


async def test_anywhere_all_countries_down(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get("https://waterlevel.ie/geojson/latest/", exc=aiohttp.ClientError("down"))
    aioclient_mock.get(EA_STATIONS_URL, exc=aiohttp.ClientError("down"))
    aioclient_mock.get(sepa_url("getStationList"), exc=aiohttp.ClientError("down"))
    flow_id = await _start_anywhere(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    assert result["step_id"] == "anywhere"
    assert result["errors"] == {"base": "anywhere_unreachable"}


async def test_anywhere_skips_configured_stations(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _entry(hass)
    _mock_all_countries(aioclient_mock)
    flow_id = await _start_anywhere(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    options = result["data_schema"].schema["station"].config["options"]
    assert "ea:3400TH" not in [option["value"] for option in options]


async def test_anywhere_station_errors_stay_on_the_step(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_all_countries(aioclient_mock)
    aioclient_mock.get(EA_STATION_URL.format(ref="3400TH"), status=404)
    _mock_ea_latest(aioclient_mock)
    flow_id = await _start_anywhere(hass)
    await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "ea:3400TH"})
    assert result["step_id"] == "anywhere_station"
    assert result["errors"] == {"base": "station_no_data"}


# --- Other countries: one entry per country, a subentry per station -----------------------

# The first fake station is here, the second 13 km away, and the third is not in range
FAKELAND = {CONF_LOCATION: {"latitude": 53.0, "longitude": -7.0, CONF_RADIUS: 50000}}


def _map_default(result: Any) -> dict[str, Any]:
    """Where a location form opens."""
    return next(iter(result["data_schema"].schema)).default()


async def _start_country(hass: HomeAssistant) -> str:
    """Open the flow at the country list."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    assert result["step_id"] == "country"
    options = result["data_schema"].schema["country"].config["options"]
    assert {"value": "fake", "label": "Fakeland"} in options
    return result["flow_id"]


async def _start_fakeland_search(hass: HomeAssistant) -> str:
    flow_id = await _start_country(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, {"country": "fake"})
    assert result["step_id"] == "country_intro"
    result = await hass.config_entries.flow.async_configure(flow_id, {})
    assert result["step_id"] == "country_location"
    return flow_id


@pytest.mark.usefixtures("fake_country")
async def test_the_country_intro_names_the_publisher_and_the_licence(
    hass: HomeAssistant,
) -> None:
    flow_id = await _start_country(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, {"country": "fake"})
    assert result["step_id"] == "country_intro"
    assert result["description_placeholders"] == {
        "country": "Fakeland",
        "publisher": "Fakeland Water Agency",
        "attribution": "Contains Fakeland Water Agency data.",
        "licence": "Fakeland Open Licence",
    }


@pytest.mark.usefixtures("fake_country")
async def test_a_country_entry_is_created_with_its_stations(hass: HomeAssistant) -> None:
    flow_id = await _start_fakeland_search(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, FAKELAND)
    assert result["step_id"] == "country_stations"
    options = result["data_schema"].schema["stations"].config["options"]
    # Closest first, and the station out of range is left out
    assert [option["value"] for option in options] == ["A1", "B2"]
    assert options[0]["label"].startswith("Upper Weir, River Fake (A1), ")

    result = await hass.config_entries.flow.async_configure(flow_id, {"stations": ["A1", "B2"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Fakeland"
    assert result["data"] == {"entry_kind": "country", "source": "fake"}
    entry = result["result"]
    assert entry.unique_id == "country_fake"
    subentries = sorted(entry.subentries.values(), key=lambda sub: sub.unique_id)
    assert [sub.unique_id for sub in subentries] == ["fake_A1", "fake_B2"]
    assert subentries[0].subentry_type == "station"
    assert subentries[0].title == "Upper Weir, River Fake"
    assert subentries[0].data["station"] == "A1"


@pytest.mark.usefixtures("fake_country")
async def test_stations_already_added_are_not_listed(hass: HomeAssistant) -> None:
    country_entry(hass, "A1")
    flow_id = await _start_fakeland_search(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, FAKELAND)
    options = result["data_schema"].schema["stations"].config["options"]
    assert [option["value"] for option in options] == ["B2"]


@pytest.mark.usefixtures("fake_country")
async def test_a_country_that_has_an_entry_gets_the_stations_added_to_it(
    hass: HomeAssistant,
) -> None:
    entry = country_entry(hass, "A1")
    flow_id = await _start_fakeland_search(hass)
    await hass.config_entries.flow.async_configure(flow_id, FAKELAND)
    result = await hass.config_entries.flow.async_configure(flow_id, {"stations": ["B2"]})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "stations_added"
    assert sorted(sub.unique_id for sub in entry.subentries.values()) == ["fake_A1", "fake_B2"]
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1


@pytest.mark.usefixtures("fake_country")
async def test_choosing_no_station_asks_again(hass: HomeAssistant) -> None:
    flow_id = await _start_fakeland_search(hass)
    await hass.config_entries.flow.async_configure(flow_id, FAKELAND)
    result = await hass.config_entries.flow.async_configure(flow_id, {"stations": []})
    assert result["step_id"] == "country_stations"
    assert result["errors"] == {"base": "no_stations_selected"}


@pytest.mark.usefixtures("fake_country")
async def test_a_country_search_with_nothing_nearby_stays_on_the_step(
    hass: HomeAssistant,
) -> None:
    flow_id = await _start_fakeland_search(hass)
    far = {CONF_LOCATION: {"latitude": 48.0, "longitude": -7.0, CONF_RADIUS: 10000}}
    result = await hass.config_entries.flow.async_configure(flow_id, far)
    assert result["step_id"] == "country_location"
    # The message says how far the nearest station is, and the map moves to it
    assert result["errors"] == {"base": "nearest_station"}
    placeholders = result["description_placeholders"]
    assert placeholders["country"] == "Fakeland"
    assert placeholders["nearest"] == "Upper Weir, River Fake"
    assert placeholders["distance"] == "556"
    assert _map_default(result) == {"latitude": 53.0, "longitude": -7.0, "radius": 15000}

    # Searching where the map now is finds it
    result = await hass.config_entries.flow.async_configure(
        flow_id, {CONF_LOCATION: _map_default(result)}
    )
    assert result["step_id"] == "country_stations"


@pytest.mark.usefixtures("fake_country")
async def test_a_country_with_every_station_added_has_no_nearest_to_offer(
    hass: HomeAssistant,
) -> None:
    country_entry(hass, "A1", "B2", "C3")
    flow_id = await _start_fakeland_search(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, FAKELAND)
    assert result["step_id"] == "country_location"
    assert result["errors"] == {"base": "no_nearby_stations"}
    # The map stays where the user put it
    assert _map_default(result) == FAKELAND[CONF_LOCATION]


@pytest.mark.usefixtures("fake_country")
@pytest.mark.parametrize(
    ("wider_fails", "error"), [(False, "nearest_station"), (True, "no_nearby_stations")]
)
async def test_a_source_that_searches_by_radius_is_asked_again_for_the_nearest(
    hass: HomeAssistant, wider_fails: bool, error: str
) -> None:
    searches: list[float] = []

    async def search(self: FakeProvider, latitude: float, longitude: float, radius: float) -> Any:
        searches.append(radius)
        if len(searches) > 1 and wider_fails:
            raise WaterlevelError("down")
        # Like a source that filters by distance itself: only the wide search reaches
        return list(STATIONS.values()) if radius > 100_000 else []

    flow_id = await _start_fakeland_search(hass)
    near = {CONF_LOCATION: {"latitude": 53.5, "longitude": -7.0, CONF_RADIUS: 10000}}
    with patch.object(FakeProvider, "async_search", search):
        result = await hass.config_entries.flow.async_configure(flow_id, near)
    assert searches == [10000, FakeProvider.nearest_reach]
    assert result["errors"] == {"base": error}


@pytest.mark.usefixtures("fake_country")
@pytest.mark.parametrize(
    ("home", "bounds", "start", "opens_at"),
    [
        # Home is inside the country: the search opens there
        ((53.2, -7.2), (51.0, -11.0, 56.0, -5.0), None, (53.2, -7.2, 15000)),
        # Home is abroad: it opens in the middle of the country, with a wider circle
        ((51.2, 3.8), (51.0, -11.0, 56.0, -5.0), None, (53.5, -8.0, 50000)),
        # A country can say where its gauges are when its middle has few
        ((51.2, 3.8), (51.0, -11.0, 56.0, -5.0), (52.0, -7.5), (52.0, -7.5, 50000)),
        # A country that says nothing of where it is opens at home
        ((51.2, 3.8), None, None, (51.2, 3.8, 15000)),
    ],
)
async def test_a_country_search_opens_in_the_country(
    hass: HomeAssistant,
    home: tuple[float, float],
    bounds: tuple[float, float, float, float] | None,
    start: tuple[float, float] | None,
    opens_at: tuple[float, float, int],
) -> None:
    hass.config.latitude, hass.config.longitude = home
    with (
        patch.object(FakeProvider, "bounds", bounds),
        patch.object(FakeProvider, "search_start", start),
    ):
        result = await _start(hass, "fake")
    assert result["step_id"] == "country_location"
    latitude, longitude, radius = opens_at
    assert _map_default(result) == {"latitude": latitude, "longitude": longitude, "radius": radius}


@pytest.mark.usefixtures("real_countries")
@pytest.mark.parametrize(
    ("source", "home", "opens_at"),
    [
        # France from Belgium opens in mainland France
        ("fr", (51.2, 3.8), (46.2, 2.2)),
        # A home on Réunion is in France
        ("fr", (-21.1, 55.5), (-21.1, 55.5)),
        # A home in Alaska is in the United States
        ("us", (61.2, -149.9), (61.2, -149.9)),
        # Canada opens where its gauges are, not in the far north
        ("eccc", (51.2, 3.8), (49.9, -97.1)),
    ],
)
async def test_where_real_countries_open(
    hass: HomeAssistant, source: str, home: tuple[float, float], opens_at: tuple[float, float]
) -> None:
    hass.config.latitude, hass.config.longitude = home
    start = start_location(hass, COUNTRY_PROVIDERS[source])
    assert (round(start["latitude"], 1), round(start["longitude"], 1)) == opens_at


@pytest.mark.usefixtures("fake_country")
async def test_a_country_that_is_down_stays_on_the_step(hass: HomeAssistant) -> None:
    FakeProvider.down = True
    flow_id = await _start_fakeland_search(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, FAKELAND)
    assert result["step_id"] == "country_location"
    assert result["errors"] == {"base": "country_unreachable"}


@pytest.mark.usefixtures("fake_country")
async def test_anywhere_includes_the_other_countries(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get("https://waterlevel.ie/geojson/latest/", json={"features": []})
    aioclient_mock.get(EA_STATIONS_URL, json={"items": []})
    aioclient_mock.get(sepa_url("getStationList"), json=[["station_no"]])
    flow_id = await _start_anywhere(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, FAKELAND)
    assert result["step_id"] == "anywhere_station"
    options = result["data_schema"].schema["station"].config["options"]
    assert [option["value"] for option in options] == ["fake:A1", "fake:B2"]
    assert options[0]["label"].endswith(", Fakeland")

    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "fake:B2"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == "country_fake"
    assert [sub.unique_id for sub in result["result"].subentries.values()] == ["fake_B2"]


@pytest.mark.usefixtures("fake_country")
async def test_anywhere_skips_an_other_country_that_is_down(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    FakeProvider.down = True
    _mock_all_countries(aioclient_mock)
    flow_id = await _start_anywhere(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    options = result["data_schema"].schema["station"].config["options"]
    assert {option["value"].split(":")[0] for option in options} == {"opw", "ea", "sepa"}


# --- Add station: a country entry's own button --------------------------------------------


async def _start_add_station(hass: HomeAssistant, entry: MockConfigEntry) -> str:
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "station"), context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["description_placeholders"] == {"country": "Fakeland"}
    return result["flow_id"]


@pytest.mark.usefixtures("fake_country")
async def test_add_station_adds_a_station_to_the_country(hass: HomeAssistant) -> None:
    entry = country_entry(hass, "A1")
    flow_id = await _start_add_station(hass, entry)
    result = await hass.config_entries.subentries.async_configure(flow_id, FAKELAND)
    assert result["step_id"] == "station"
    # The station already added is not listed
    options = result["data_schema"].schema["station"].config["options"]
    assert [option["value"] for option in options] == ["B2"]

    result = await hass.config_entries.subentries.async_configure(flow_id, {"station": "B2"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Lower Bridge, River Fake"
    assert sorted(sub.unique_id for sub in entry.subentries.values()) == ["fake_A1", "fake_B2"]


@pytest.mark.usefixtures("fake_country")
async def test_add_station_errors_stay_on_the_step(hass: HomeAssistant) -> None:
    entry = country_entry(hass)
    flow_id = await _start_add_station(hass, entry)
    far = {CONF_LOCATION: {"latitude": 48.0, "longitude": -7.0, CONF_RADIUS: 10000}}
    result = await hass.config_entries.subentries.async_configure(flow_id, far)
    assert result["errors"] == {"base": "nearest_station"}
    assert result["description_placeholders"]["nearest"] == "Upper Weir, River Fake"
    assert _map_default(result) == {"latitude": 53.0, "longitude": -7.0, "radius": 15000}


@pytest.mark.usefixtures("fake_country")
async def test_add_station_with_every_station_added_has_no_nearest_to_offer(
    hass: HomeAssistant,
) -> None:
    entry = country_entry(hass, "A1", "B2", "C3")
    flow_id = await _start_add_station(hass, entry)
    result = await hass.config_entries.subentries.async_configure(flow_id, FAKELAND)
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "no_nearby_stations"}


@pytest.mark.usefixtures("fake_country")
async def test_add_station_when_the_country_is_down(hass: HomeAssistant) -> None:
    entry = country_entry(hass)
    flow_id = await _start_add_station(hass, entry)
    FakeProvider.down = True
    result = await hass.config_entries.subentries.async_configure(flow_id, FAKELAND)
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "country_unreachable"}


@pytest.mark.usefixtures("fake_country")
async def test_only_a_country_entry_has_an_add_station_button(hass: HomeAssistant) -> None:
    flow = WaterlevelConfigFlow
    assert set(flow.async_get_supported_subentry_types(country_entry(hass))) == {"station"}
    assert flow.async_get_supported_subentry_types(_entry(hass)) == {}


@pytest.mark.usefixtures("fake_country")
@pytest.mark.parametrize(
    ("no_data", "down", "error"),
    [(True, False, "station_no_data"), (False, True, "country_unreachable")],
)
async def test_a_station_that_cannot_be_read_stays_on_the_step(
    hass: HomeAssistant, no_data: bool, down: bool, error: str
) -> None:
    flow_id = await _start_fakeland_search(hass)
    await hass.config_entries.flow.async_configure(flow_id, FAKELAND)
    FakeProvider.no_data = {"A1"} if no_data else set()
    FakeProvider.down = down
    result = await hass.config_entries.flow.async_configure(flow_id, {"stations": ["A1"]})
    assert result["step_id"] == "country_stations"
    assert result["errors"] == {"base": error}


@pytest.mark.usefixtures("fake_country")
@pytest.mark.parametrize(
    ("no_data", "down", "error"),
    [(True, False, "station_no_data"), (False, True, "country_unreachable")],
)
async def test_add_station_for_a_station_that_cannot_be_read(
    hass: HomeAssistant, no_data: bool, down: bool, error: str
) -> None:
    entry = country_entry(hass)
    flow_id = await _start_add_station(hass, entry)
    await hass.config_entries.subentries.async_configure(flow_id, FAKELAND)
    FakeProvider.no_data = {"A1"} if no_data else set()
    FakeProvider.down = down
    result = await hass.config_entries.subentries.async_configure(flow_id, {"station": "A1"})
    assert result["step_id"] == "station"
    assert result["errors"] == {"base": error}


@pytest.mark.usefixtures("fake_country")
async def test_anywhere_station_that_cannot_be_read_stays_on_the_step(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get("https://waterlevel.ie/geojson/latest/", json={"features": []})
    aioclient_mock.get(EA_STATIONS_URL, json={"items": []})
    aioclient_mock.get(sepa_url("getStationList"), json=[["station_no"]])
    flow_id = await _start_anywhere(hass)
    await hass.config_entries.flow.async_configure(flow_id, FAKELAND)
    FakeProvider.no_data = {"A1"}
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "fake:A1"})
    assert result["step_id"] == "anywhere_station"
    assert result["errors"] == {"base": "station_no_data"}


async def test_the_country_picture_is_served_for_the_map_and_country_steps(
    hass: HomeAssistant, hass_client_no_auth: Any
) -> None:
    # Both steps show it, and opening both serves it once
    await _start_anywhere(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    assert result["description_placeholders"] == {"country_map": COUNTRY_MAP_URL}

    client = await hass_client_no_auth()
    response = await client.get(COUNTRY_MAP_URL)
    assert response.status == 200
    assert response.headers["Content-Type"] == "image/svg+xml"
    assert "<svg" in await response.text()


# ── A country that needs the user's own API key ───────────────────────────────

NVE_PARAMETERS = f"{NVE_URL}/Parameters"
NVE_AREA = {CONF_LOCATION: {"latitude": 60.1, "longitude": 10.2, CONF_RADIUS: 30000}}


async def _norway_key_step(hass: HomeAssistant) -> Any:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "no"})
    assert result["step_id"] == "country_intro"
    return await hass.config_entries.flow.async_configure(result["flow_id"], {})


@pytest.mark.usefixtures("real_countries")
async def test_a_country_that_needs_a_key_asks_for_it_and_stores_it(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    result = await _norway_key_step(hass)
    assert result["step_id"] == "country_credentials"
    assert result["description_placeholders"]["key_url"] == "https://hydapi.nve.no/Users"

    # A refused key, then a source that can't be reached, then a key that works
    aioclient_mock.get(NVE_PARAMETERS, status=401)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"api_key": "bad"})
    assert result["errors"] == {"base": "invalid_auth"}
    aioclient_mock.clear_requests()
    aioclient_mock.get(NVE_PARAMETERS, status=500)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"api_key": "bad"})
    assert result["errors"] == {"base": "country_unreachable"}
    aioclient_mock.clear_requests()
    aioclient_mock.get(NVE_PARAMETERS, json={"data": []})
    aioclient_mock.get(f"{NVE_URL}/Series", json=NVE_SERIES)
    aioclient_mock.get(f"{NVE_URL}/Observations", json=NVE_OBSERVATIONS)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"api_key": " good-key "}
    )
    assert result["step_id"] == "country_location"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], NVE_AREA)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["6.10.0"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["api_key"] == "good-key"
    # The search and the station check both sent it
    assert all(call[3]["X-API-Key"] == "good-key" for call in aioclient_mock.mock_calls)


@pytest.mark.usefixtures("real_countries")
async def test_a_country_that_is_set_up_does_not_ask_for_its_key_again(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    MockConfigEntry(
        domain=DOMAIN,
        unique_id="country_no",
        data={"entry_kind": "country", "source": "no", "api_key": "kept"},
    ).add_to_hass(hass)
    result = await _norway_key_step(hass)
    assert result["step_id"] == "country_location"

    aioclient_mock.get(f"{NVE_URL}/Series", json=NVE_SERIES)
    aioclient_mock.get(f"{NVE_URL}/Observations", json=NVE_OBSERVATIONS)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], NVE_AREA)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["6.10.0"]}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "stations_added"
    assert aioclient_mock.mock_calls[0][3]["X-API-Key"] == "kept"


async def test_the_map_search_skips_a_country_whose_key_is_not_set_up(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    # Norway alone, as some other countries have no bounds and are always searched
    with patch.dict(COUNTRY_PROVIDERS, {"no": NorwayProvider}, clear=True):
        await _check_map_search_with_a_key(hass, aioclient_mock)


async def _start_map_search(hass: HomeAssistant) -> str:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "anywhere"}
    )
    return result["flow_id"]


async def _check_map_search_with_a_key(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    flow_id = await _start_map_search(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, NVE_AREA)
    # Norway is the only country there, and without a key it isn't asked
    assert result["errors"] == {"base": "no_nearby_stations"}
    assert aioclient_mock.call_count == 0

    # Once it is set up the map searches it, with its key
    MockConfigEntry(
        domain=DOMAIN,
        unique_id="country_no",
        data={"entry_kind": "country", "source": "no", "api_key": "kept"},
    ).add_to_hass(hass)
    aioclient_mock.get(f"{NVE_URL}/Series", json=NVE_SERIES)
    flow_id = await _start_map_search(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, NVE_AREA)
    assert result["step_id"] == "anywhere_station"
    assert aioclient_mock.mock_calls[0][3]["X-API-Key"] == "kept"


@pytest.mark.usefixtures("real_countries")
async def test_reauth_replaces_a_refused_key(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="country_no",
        data={"entry_kind": "country", "source": "no", "api_key": "old"},
    )
    entry.add_to_hass(hass)
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    assert result["description_placeholders"]["country"] == "Norway"

    aioclient_mock.get(NVE_PARAMETERS, status=401)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"api_key": "bad"})
    assert result["errors"] == {"base": "invalid_auth"}
    aioclient_mock.clear_requests()
    aioclient_mock.get(NVE_PARAMETERS, exc=aiohttp.ClientError("down"))
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"api_key": "bad"})
    assert result["errors"] == {"base": "country_unreachable"}
    aioclient_mock.clear_requests()
    aioclient_mock.get(NVE_PARAMETERS, json={"data": []})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"api_key": "new"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data["api_key"] == "new"


@pytest.mark.usefixtures("real_countries")
async def test_reconfigure_changes_a_working_key(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="country_no",
        data={"entry_kind": "country", "source": "no", "api_key": "old"},
    )
    entry.add_to_hass(hass)
    result = await entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "reconfigure"
    assert result["description_placeholders"]["country"] == "Norway"

    aioclient_mock.get(NVE_PARAMETERS, status=403)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"api_key": "bad"})
    assert result["errors"] == {"base": "invalid_auth"}
    aioclient_mock.clear_requests()
    aioclient_mock.get(NVE_PARAMETERS, exc=aiohttp.ClientError("down"))
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"api_key": "bad"})
    assert result["errors"] == {"base": "country_unreachable"}
    aioclient_mock.clear_requests()
    aioclient_mock.get(NVE_PARAMETERS, json={"data": []})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"api_key": " new "})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data["api_key"] == "new"


@pytest.mark.usefixtures("real_countries")
async def test_reconfigure_has_nothing_to_change_without_a_key(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="country_fr",
        data={"entry_kind": "country", "source": "fr"},
    )
    entry.add_to_hass(hass)
    result = await entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "nothing_to_reconfigure"
