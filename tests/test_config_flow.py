"""Tests for the Waterlevel.ie config flow."""

from __future__ import annotations

from typing import Any

import aiohttp
from homeassistant import config_entries
from homeassistant.const import CONF_LOCATION, CONF_RADIUS
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.water_levels.config_flow import WaterlevelConfigFlow, normalize_station
from custom_components.water_levels.const import (
    DOMAIN,
    EA_LATEST_URL,
    EA_STATION_URL,
    EA_STATIONS_URL,
    ECCC_REALTIME_URL,
    ECCC_STATIONS_URL,
    GEOJSON_URL,
    IMGW_BASE_URL,
    IMGW_STATION_URL,
    PEGELONLINE_STATIONS_URL,
    SENSOR_TYPES,
)

from .fake_country import FakeProvider, country_entry
from .test_canada import (
    EMPTY as CANADA_EMPTY,
    LOCATION as CANADA_LOCATION,
    RECENT as CANADA_RECENT,
    STATIONS as CANADA_STATIONS,
    _entry as canada_entry,
)
from .test_england import LEVEL, MEASURES, SCALE, _entry, _reading, station_json
from .test_germany import (
    NUMBER as DE_NUMBER,
    STATION_URL as DE_STATION_URL,
    station_json as de_station_json,
)
from .test_poland import REF as PL_REF, station_json as pl_station_json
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


async def test_menu(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.MENU
    assert result["menu_options"] == [
        "ireland",
        "england",
        "scotland",
        "germany",
        "poland",
        "canada",
        "anywhere",
    ]


async def test_ireland_offers_the_ways_to_find_a_station(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "ireland"}
    )
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "ireland"
    assert result["menu_options"] == ["nearby", "river", "station_number"]


async def test_station_number_creates_entry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_station(aioclient_mock)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "ireland"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "station_number"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "station_number"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"station": "https://waterlevel.ie/0000014029/"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Graiguenamanagh Upper"
    assert result["data"] == {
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
    }


async def test_station_number_invalid_then_valid(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_station(aioclient_mock)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "ireland"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "station_number"}
    )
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
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "ireland"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "station_number"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"station": "99999"})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "station_number"
    assert result["errors"] == {"station": "station_not_found"}


async def test_station_number_already_configured(hass: HomeAssistant) -> None:
    MockConfigEntry(domain=DOMAIN, unique_id=f"{DOMAIN}_14029").add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "ireland"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "station_number"}
    )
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
    MockConfigEntry(domain=DOMAIN, unique_id=f"{DOMAIN}_14019").add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "ireland"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "river"}
    )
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
    assert result["type"] is FlowResultType.CREATE_ENTRY
    # The river picker's name wins over the station page title
    assert result["title"] == "Graiguenamanagh"


async def test_river_list_unreachable_aborts(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get("https://waterlevel.ie/group/list/", exc=aiohttp.ClientError())
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "ireland"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "river"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "cannot_load_rivers"


async def test_river_stations_unreachable_shows_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get("https://waterlevel.ie/group/list/", text=GROUP_LIST_HTML)
    aioclient_mock.get("https://waterlevel.ie/group/7/", exc=TimeoutError())
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "ireland"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "river"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"group": "7"})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "river"
    assert result["errors"] == {"base": "cannot_connect"}


async def test_river_with_no_new_stations(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get("https://waterlevel.ie/group/list/", text=GROUP_LIST_HTML)
    aioclient_mock.get("https://waterlevel.ie/group/3/", text="<p>nothing</p>")
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "ireland"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "river"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"group": "3"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"group": "no_stations"}


async def test_station_number_cannot_connect(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get("https://waterlevel.ie/0000014029/", exc=aiohttp.ClientError())
    for sensor in SENSOR_TYPES:
        aioclient_mock.get(
            f"https://waterlevel.ie/data/day/14029_{sensor}.csv", exc=aiohttp.ClientError()
        )
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "ireland"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "station_number"}
    )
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


async def _start_nearby(hass: HomeAssistant) -> dict:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "ireland"}
    )
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "nearby"}
    )


@pytest.mark.usefixtures("mock_setup_entry")
async def test_nearby_lists_closest_first(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    hass.config.latitude, hass.config.longitude = 52.55, -6.97
    aioclient_mock.get("https://waterlevel.ie/geojson/latest/", json=LATEST_STATIONS)
    _mock_station(aioclient_mock)
    # Already added, so not listed
    MockConfigEntry(domain=DOMAIN, unique_id=f"{DOMAIN}_01041").add_to_hass(hass)

    result = await _start_nearby(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "nearby"
    location = next(key for key in result["data_schema"].schema if key == "location")
    assert location.default() == {"latitude": 52.55, "longitude": -6.97, "radius": 15000}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"location": {"latitude": 52.55, "longitude": -6.97, "radius": 500000}},
    )
    assert result["step_id"] == "nearby_station"
    options = result["data_schema"].schema["station"].config["options"]
    assert [o["value"] for o in options] == ["14029", "14019"]
    assert options[0]["label"] == "Graiguenamanagh (14029), 1.8 km"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"station": "14029"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Graiguenamanagh"


async def test_nearby_station_error_stays_on_step(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get("https://waterlevel.ie/geojson/latest/", json=LATEST_STATIONS)
    aioclient_mock.get("https://waterlevel.ie/0000014029/", exc=aiohttp.ClientError())
    for sensor in SENSOR_TYPES:
        aioclient_mock.get(
            f"https://waterlevel.ie/data/day/14029_{sensor}.csv", exc=aiohttp.ClientError()
        )
    result = await _start_nearby(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"location": {"latitude": 52.55, "longitude": -6.97, "radius": 15000}},
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"station": "14029"})
    assert result["step_id"] == "nearby_station"
    assert result["errors"] == {"base": "cannot_connect"}


async def test_nearby_none_in_range(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get("https://waterlevel.ie/geojson/latest/", json=LATEST_STATIONS)
    result = await _start_nearby(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"location": {"latitude": 51.9, "longitude": -10.0, "radius": 5000}},
    )
    assert result["step_id"] == "nearby"
    assert result["errors"] == {"base": "no_nearby_stations"}
    # The form keeps the location that was searched
    location = next(key for key in result["data_schema"].schema if key == "location")
    assert location.default()["radius"] == 5000


async def test_nearby_cannot_connect(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get("https://waterlevel.ie/geojson/latest/", exc=aiohttp.ClientError())
    result = await _start_nearby(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"location": {"latitude": 52.55, "longitude": -6.97, "radius": 15000}},
    )
    assert result["step_id"] == "nearby"
    assert result["errors"] == {"base": "cannot_connect"}


# --- config flow -----------------------------------------------------------------------

LOCATION = {CONF_LOCATION: {"latitude": 51.415, "longitude": -0.309, CONF_RADIUS: 5000}}


def _mock_ea_latest(aioclient_mock: AiohttpClientMocker, *measures: str) -> None:
    """The latest-readings feed, with a reading for each measure (the level by default)."""
    items = [_reading(measure, 1.0) for measure in measures or (LEVEL,)]
    aioclient_mock.get(EA_LATEST_URL.split("?")[0], json={"items": items})


async def _start_england(hass: HomeAssistant) -> str:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "england"}
    )
    assert result["step_id"] == "england"
    return result["flow_id"]


async def test_england_flow_creates_an_entry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, mock_setup_entry: Any
) -> None:
    far = station_json(stationReference="FAR", label="Far away", lat=51.9)
    aioclient_mock.get(EA_STATIONS_URL, json={"items": [station_json(), far]})
    aioclient_mock.get(EA_STATION_URL.format(ref="3400TH"), json={"items": station_json()})
    _mock_ea_latest(aioclient_mock)
    flow_id = await _start_england(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, LOCATION)
    assert result["step_id"] == "england_station"
    # The station outside the radius is not listed
    options = result["data_schema"].schema["station"].config["options"]
    assert [o["value"] for o in options] == ["3400TH"]
    assert "River Thames" in options[0]["label"]

    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "3400TH"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Kingston"
    assert result["data"]["source"] == "ea"
    # The test station also has a downstream level measure
    assert result["data"]["available_sensors"] == ["0001", "discharge", "downstream_water_level"]
    assert result["data"]["extra_measures"] == {
        "downstream_water_level": "3400TH-level-downstage-i-15_min-mASD"
    }
    assert result["data"]["level_measure"] == LEVEL
    assert result["data"]["station_info"]["levels"] == SCALE
    assert result["result"].unique_id == f"{DOMAIN}_ea_3400TH"


async def test_england_flow_without_flow_or_catchment(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, mock_setup_entry: Any
) -> None:
    plain = station_json(measures=MEASURES[:2], catchmentName=None, riverName=None)
    aioclient_mock.get(EA_STATIONS_URL, json={"items": [plain]})
    aioclient_mock.get(EA_STATION_URL.format(ref="3400TH"), json={"items": plain})
    _mock_ea_latest(aioclient_mock)
    flow_id = await _start_england(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, LOCATION)
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "3400TH"})
    assert result["data"]["available_sensors"] == ["0001"]
    assert result["data"]["station_info"]["details"] == {"status": "active"}


async def test_england_flow_skips_configured_stations(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _entry(hass)
    aioclient_mock.get(EA_STATIONS_URL, json={"items": [station_json()]})
    flow_id = await _start_england(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, LOCATION)
    assert result["step_id"] == "england"
    assert result["errors"] == {"base": "no_nearby_stations"}


async def test_england_flow_nothing_nearby(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(EA_STATIONS_URL, json={"items": []})
    flow_id = await _start_england(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, LOCATION)
    assert result["errors"] == {"base": "no_nearby_stations"}


async def test_england_flow_cannot_connect(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(EA_STATIONS_URL, exc=aiohttp.ClientError("down"))
    flow_id = await _start_england(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, LOCATION)
    assert result["errors"] == {"base": "england_unreachable"}


@pytest.mark.parametrize(
    ("kwargs", "errors"),
    [
        ({"status": 404}, {"station": "england_station_not_found"}),
        ({"exc": aiohttp.ClientError("down")}, {"base": "england_unreachable"}),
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
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "3400TH"})
    assert result["step_id"] == "england_station"
    assert result["errors"] == errors


async def test_england_station_that_has_stopped_reporting_is_refused(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(EA_STATIONS_URL, json={"items": [station_json()]})
    aioclient_mock.get(EA_STATION_URL.format(ref="3400TH"), json={"items": station_json()})
    _mock_ea_latest(aioclient_mock, "SOME-OTHER-MEASURE")
    flow_id = await _start_england(hass)
    await hass.config_entries.flow.async_configure(flow_id, LOCATION)
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "3400TH"})
    assert result["step_id"] == "england_station"
    assert result["errors"] == {"station": "england_station_silent"}


async def test_england_station_with_a_lone_measure_object_is_added(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, mock_setup_entry: Any
) -> None:
    # The single-station endpoint sends one measure as an object, not a list
    lone = station_json(measures=MEASURES[1])
    aioclient_mock.get(EA_STATIONS_URL, json={"items": [lone]})
    aioclient_mock.get(EA_STATION_URL.format(ref="3400TH"), json={"items": lone})
    _mock_ea_latest(aioclient_mock)
    flow_id = await _start_england(hass)
    await hass.config_entries.flow.async_configure(flow_id, LOCATION)
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "3400TH"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["level_measure"] == LEVEL


# --- Scotland (SEPA) ---------------------------------------------------------------------


async def _start_scotland(hass: HomeAssistant) -> str:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "scotland"}
    )
    assert result["step_id"] == "scotland"
    return result["flow_id"]


async def test_scotland_flow_creates_an_entry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, mock_setup_entry: Any
) -> None:
    aioclient_mock.get(sepa_url("getStationList"), json=SEPA_STATIONS)
    flow_id = await _start_scotland(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, SEPA_LOCATION)
    assert result["step_id"] == "scotland_station"
    options = result["data_schema"].schema["station"].config["options"]
    assert [o["value"] for o in options] == ["234253"]
    assert "Helmsdale" in options[0]["label"]

    aioclient_mock.clear_requests()
    aioclient_mock.get(
        sepa_url("getTimeseriesList"), json=[["ts_id", "station_no"], ["57759010", "234253"]]
    )
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "234253"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Kilphedir"
    assert result["data"]["source"] == "sepa"
    assert result["data"]["level_ts"] == "57759010"
    assert result["result"].unique_id == f"{DOMAIN}_sepa_234253"


async def test_scotland_flow_adds_the_rain_gauge_a_station_has(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, mock_setup_entry: Any
) -> None:
    aioclient_mock.get(sepa_url("getStationList"), json=SEPA_STATIONS)
    flow_id = await _start_scotland(hass)
    await hass.config_entries.flow.async_configure(flow_id, SEPA_LOCATION)

    aioclient_mock.clear_requests()
    levels = [["ts_id", "station_no"], ["57759010", "234253"]]
    rain = [["ts_id", "station_no"], ["52454010", "234253"]]
    aioclient_mock.get(sepa_url("getTimeseriesList") + "&parametertype_name=S", json=levels)
    aioclient_mock.get(sepa_url("getTimeseriesList") + "&parametertype_name=Q", json=[["ts_id"]])
    aioclient_mock.get(sepa_url("getTimeseriesList") + "&parametertype_name=Precip", json=rain)
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "234253"})
    assert result["data"]["rain_ts"] == "52454010"
    assert result["data"]["available_sensors"] == ["0001", "rainfall"]


async def test_scotland_flow_survives_a_rain_gauge_lookup_failure(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, mock_setup_entry: Any
) -> None:
    aioclient_mock.get(sepa_url("getStationList"), json=SEPA_STATIONS)
    flow_id = await _start_scotland(hass)
    await hass.config_entries.flow.async_configure(flow_id, SEPA_LOCATION)

    aioclient_mock.clear_requests()
    levels = [["ts_id", "station_no"], ["57759010", "234253"]]
    aioclient_mock.get(sepa_url("getTimeseriesList") + "&parametertype_name=S", json=levels)
    aioclient_mock.get(sepa_url("getTimeseriesList") + "&parametertype_name=Q", json=[["ts_id"]])
    aioclient_mock.get(sepa_url("getTimeseriesList") + "&parametertype_name=Precip", status=500)
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "234253"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["rain_ts"] is None
    assert result["data"]["available_sensors"] == ["0001"]


async def test_scotland_flow_nothing_nearby(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(sepa_url("getStationList"), json=SEPA_STATIONS)
    flow_id = await _start_scotland(hass)
    far = {CONF_LOCATION: {"latitude": 50.0, "longitude": 0.0, CONF_RADIUS: 1000}}
    result = await hass.config_entries.flow.async_configure(flow_id, far)
    assert result["errors"] == {"base": "no_nearby_stations"}


async def test_scotland_flow_skips_configured_stations(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    from .test_sepa import _entry as sepa_entry

    sepa_entry(hass)
    aioclient_mock.get(sepa_url("getStationList"), json=SEPA_STATIONS)
    flow_id = await _start_scotland(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, SEPA_LOCATION)
    assert result["errors"] == {"base": "no_nearby_stations"}


async def test_scotland_flow_cannot_connect(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(sepa_url("getStationList"), exc=aiohttp.ClientError("down"))
    flow_id = await _start_scotland(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, SEPA_LOCATION)
    assert result["errors"] == {"base": "scotland_unreachable"}


@pytest.mark.parametrize(
    ("kwargs", "errors"),
    [
        ({"json": [["ts_id", "station_no"]]}, {"station": "scotland_station_not_found"}),
        ({"exc": aiohttp.ClientError("down")}, {"base": "scotland_unreachable"}),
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
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "234253"})
    assert result["step_id"] == "scotland_station"
    assert result["errors"] == errors


# --- Anywhere: every country from one location -------------------------------------
# --- Canada (ECCC) -----------------------------------------------------------------------


async def _start_canada(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> str:
    aioclient_mock.get(ECCC_STATIONS_URL, json=CANADA_STATIONS)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "canada"}
    )
    assert result["step_id"] == "canada"
    return result["flow_id"]


async def test_canada_flow_creates_an_entry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, mock_setup_entry: Any
) -> None:
    flow_id = await _start_canada(hass, aioclient_mock)
    result = await hass.config_entries.flow.async_configure(flow_id, CANADA_LOCATION)
    assert result["step_id"] == "canada_station"
    options = result["data_schema"].schema["station"].config["options"]
    assert [o["value"] for o in options] == ["05BH004"]
    assert "(05BH004)" in options[0]["label"]

    aioclient_mock.get(ECCC_REALTIME_URL, json=CANADA_RECENT)
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "05BH004"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Bow River At Calgary"
    assert result["data"]["source"] == "eccc"
    assert result["data"]["available_sensors"] == ["0001", "discharge"]
    assert result["result"].unique_id == f"{DOMAIN}_eccc_05BH004"
    # The search asks only for stations inside the box around the location
    bbox = aioclient_mock.mock_calls[0][1].query["bbox"].split(",")
    assert float(bbox[0]) < -114.07 < float(bbox[2])
    assert float(bbox[1]) < 51.05 < float(bbox[3])


async def test_canada_flow_nothing_nearby(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    flow_id = await _start_canada(hass, aioclient_mock)
    far = {CONF_LOCATION: {"latitude": 60.0, "longitude": -100.0, CONF_RADIUS: 1000}}
    result = await hass.config_entries.flow.async_configure(flow_id, far)
    assert result["errors"] == {"base": "no_nearby_stations"}


async def test_canada_flow_skips_configured_stations(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    canada_entry(hass)
    flow_id = await _start_canada(hass, aioclient_mock)
    result = await hass.config_entries.flow.async_configure(flow_id, CANADA_LOCATION)
    assert result["errors"] == {"base": "no_nearby_stations"}


async def test_canada_flow_cannot_connect(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    flow_id = await _start_canada(hass, aioclient_mock)
    aioclient_mock.clear_requests()
    aioclient_mock.get(ECCC_STATIONS_URL, exc=aiohttp.ClientError("down"))
    result = await hass.config_entries.flow.async_configure(flow_id, CANADA_LOCATION)
    assert result["errors"] == {"base": "canada_unreachable"}


@pytest.mark.parametrize(
    ("kwargs", "errors"),
    [
        ({"json": CANADA_EMPTY}, {"station": "canada_station_not_found"}),
        ({"exc": aiohttp.ClientError("down")}, {"base": "canada_unreachable"}),
    ],
)
async def test_canada_station_errors_stay_on_the_step(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    kwargs: dict[str, Any],
    errors: dict[str, str],
) -> None:
    flow_id = await _start_canada(hass, aioclient_mock)
    await hass.config_entries.flow.async_configure(flow_id, CANADA_LOCATION)
    aioclient_mock.get(ECCC_REALTIME_URL, **kwargs)
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "05BH004"})
    assert result["step_id"] == "canada_station"
    assert result["errors"] == errors


# --- Anywhere: all three countries from one location -------------------------------------

# The middle of the Irish Sea, with a radius that reaches stations in every country: the
# German and Polish test stations are far away, so they are placed by the mocks below
EVERYWHERE = {CONF_LOCATION: {"latitude": 53.5, "longitude": -4.5, CONF_RADIUS: 2000000}}


def _mock_all_countries(aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.get("https://waterlevel.ie/geojson/latest/", json=LATEST_STATIONS)
    aioclient_mock.get(EA_STATIONS_URL, json={"items": [station_json()]})
    aioclient_mock.get(sepa_url("getStationList"), json=SEPA_STATIONS)
    aioclient_mock.get(PEGELONLINE_STATIONS_URL, json=[de_station_json()])
    aioclient_mock.get(IMGW_BASE_URL, json=[pl_station_json()])


async def _start_anywhere(hass: HomeAssistant) -> str:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "anywhere"}
    )
    assert result["step_id"] == "anywhere"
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
    assert {value.split(":")[0] for value in values} == {
        "opw",
        "ea",
        "sepa",
        "pegelonline",
        "imgw",
    }
    # Each label names its country
    labels = {option["value"].split(":")[0]: option["label"] for option in options}
    assert labels["opw"].endswith("Ireland")
    assert labels["ea"].endswith("England")
    assert labels["sepa"].endswith("Scotland")
    assert labels["pegelonline"].endswith("Germany")
    assert labels["imgw"].endswith("Poland")
    # Closest first
    distances = [float(option["label"].split(", ")[-2].removesuffix(" km")) for option in options]
    assert distances == sorted(distances)


async def test_anywhere_creates_an_irish_entry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_all_countries(aioclient_mock)
    _mock_station(aioclient_mock)
    flow_id = await _start_anywhere(hass)
    await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "opw:14029"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == f"{DOMAIN}_14029"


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
    assert result["data"]["source"] == "ea"
    assert result["result"].unique_id == f"{DOMAIN}_ea_3400TH"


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
    assert result["data"]["source"] == "sepa"
    assert result["result"].unique_id == f"{DOMAIN}_sepa_234253"


async def test_anywhere_skips_a_country_that_is_down(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_all_countries(aioclient_mock)
    aioclient_mock.clear_requests()
    aioclient_mock.get("https://waterlevel.ie/geojson/latest/", exc=aiohttp.ClientError("down"))
    aioclient_mock.get(EA_STATIONS_URL, json={"items": [station_json()]})
    aioclient_mock.get(sepa_url("getStationList"), json=SEPA_STATIONS)
    aioclient_mock.get(PEGELONLINE_STATIONS_URL, json=[de_station_json()])
    aioclient_mock.get(IMGW_BASE_URL, exc=aiohttp.ClientError("down"))
    flow_id = await _start_anywhere(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    options = result["data_schema"].schema["station"].config["options"]
    assert {option["value"].split(":")[0] for option in options} == {"ea", "sepa", "pegelonline"}


async def test_anywhere_all_countries_down(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get("https://waterlevel.ie/geojson/latest/", exc=aiohttp.ClientError("down"))
    aioclient_mock.get(EA_STATIONS_URL, exc=aiohttp.ClientError("down"))
    aioclient_mock.get(sepa_url("getStationList"), exc=aiohttp.ClientError("down"))
    aioclient_mock.get(PEGELONLINE_STATIONS_URL, exc=aiohttp.ClientError("down"))
    aioclient_mock.get(IMGW_BASE_URL, exc=aiohttp.ClientError("down"))
    flow_id = await _start_anywhere(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    assert result["step_id"] == "anywhere"
    assert result["errors"] == {"base": "anywhere_unreachable"}


async def test_anywhere_nothing_nearby(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_all_countries(aioclient_mock)
    flow_id = await _start_anywhere(hass)
    far = {CONF_LOCATION: {"latitude": 0.0, "longitude": 0.0, CONF_RADIUS: 1000}}
    result = await hass.config_entries.flow.async_configure(flow_id, far)
    assert result["errors"] == {"base": "no_nearby_stations"}


async def test_anywhere_skips_configured_stations(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    MockConfigEntry(domain=DOMAIN, unique_id=f"{DOMAIN}_ea_3400TH").add_to_hass(hass)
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
    assert result["errors"] == {"station": "england_station_not_found"}


# --- Other countries: one entry per country, a subentry per station -----------------------

# The first fake station is here, the second 13 km away, and the third is not in range
FAKELAND = {CONF_LOCATION: {"latitude": 53.0, "longitude": -7.0, CONF_RADIUS: 50000}}


async def _start_country(hass: HomeAssistant) -> str:
    """Open the flow at the country list, as the menu's "Other countries" does."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert "country" in result["menu_options"]
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    assert result["step_id"] == "country"
    options = result["data_schema"].schema["country"].config["options"]
    assert options == [{"value": "fake", "label": "Fakeland"}]
    return result["flow_id"]


async def _start_fakeland_search(hass: HomeAssistant) -> str:
    flow_id = await _start_country(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, {"country": "fake"})
    assert result["step_id"] == "country_intro"
    result = await hass.config_entries.flow.async_configure(flow_id, {})
    assert result["step_id"] == "country_location"
    return flow_id


@pytest.mark.usefixtures("fake_country")
async def test_the_menu_offers_other_countries_when_there_are_any(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["menu_options"] == [
        "ireland",
        "england",
        "scotland",
        "germany",
        "poland",
        "canada",
        "country",
        "anywhere",
    ]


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
    far = {CONF_LOCATION: {"latitude": -30.0, "longitude": 150.0, CONF_RADIUS: 10000}}
    result = await hass.config_entries.flow.async_configure(flow_id, far)
    assert result["step_id"] == "country_location"
    assert result["errors"] == {"base": "no_nearby_stations"}
    assert result["description_placeholders"]["country"] == "Fakeland"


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
    aioclient_mock.get(PEGELONLINE_STATIONS_URL, json=[])
    aioclient_mock.get(IMGW_BASE_URL, json=[])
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
    assert {option["value"].split(":")[0] for option in options} == {
        "opw",
        "ea",
        "sepa",
        "pegelonline",
        "imgw",
    }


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
    far = {CONF_LOCATION: {"latitude": -30.0, "longitude": 150.0, CONF_RADIUS: 10000}}
    result = await hass.config_entries.subentries.async_configure(flow_id, far)
    assert result["errors"] == {"base": "no_nearby_stations"}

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
    aioclient_mock.get(PEGELONLINE_STATIONS_URL, json=[])
    aioclient_mock.get(IMGW_BASE_URL, json=[])
    flow_id = await _start_anywhere(hass)
    await hass.config_entries.flow.async_configure(flow_id, FAKELAND)
    FakeProvider.no_data = {"A1"}
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "fake:A1"})
    assert result["step_id"] == "anywhere_station"
    assert result["errors"] == {"base": "station_no_data"}


async def test_anywhere_creates_a_german_entry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_all_countries(aioclient_mock)
    aioclient_mock.get(DE_STATION_URL, json=de_station_json())
    flow_id = await _start_anywhere(hass)
    await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    result = await hass.config_entries.flow.async_configure(
        flow_id, {"station": f"pegelonline:{DE_NUMBER}"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["source"] == "pegelonline"


async def test_anywhere_creates_a_polish_entry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_all_countries(aioclient_mock)
    aioclient_mock.get(IMGW_STATION_URL.format(station=PL_REF), json=[pl_station_json()])
    flow_id = await _start_anywhere(hass)
    await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": f"imgw:{PL_REF}"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["source"] == "imgw"


# --- Germany (PEGELONLINE) -----------------------------------------------------------------

COLOGNE = {CONF_LOCATION: {"latitude": 50.94, "longitude": 6.96, CONF_RADIUS: 5000}}


async def _start_single_country(hass: HomeAssistant, country: str) -> str:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": country}
    )
    assert result["step_id"] == country
    return result["flow_id"]


async def test_germany_flow_creates_an_entry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(PEGELONLINE_STATIONS_URL, json=[de_station_json()])
    aioclient_mock.get(DE_STATION_URL, json=de_station_json())
    flow_id = await _start_single_country(hass, "germany")
    result = await hass.config_entries.flow.async_configure(flow_id, COLOGNE)
    assert result["step_id"] == "germany_station"
    options = result["data_schema"].schema["station"].config["options"]
    assert [o["value"] for o in options] == [DE_NUMBER]
    assert "Rhein" in options[0]["label"]

    result = await hass.config_entries.flow.async_configure(flow_id, {"station": DE_NUMBER})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Köln"
    data = result["data"]
    assert data["source"] == "pegelonline"
    # The test station also has a water temperature series
    assert data["available_sensors"] == ["0001", "discharge", "water_temperature"]
    assert data["station_info"]["levels"]["m_i"] == 6.2
    assert data["station_info"]["details"] == {
        "river": "Rhein",
        "agency": "STANDORT KÖLN",
        "river_km": 688.0,
    }
    assert result["result"].unique_id == f"{DOMAIN}_pegelonline_{DE_NUMBER}"


async def test_germany_flow_without_flow_or_river_km(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    item = de_station_json(km=None)
    item["timeseries"] = [item["timeseries"][1]]
    aioclient_mock.get(PEGELONLINE_STATIONS_URL, json=[item])
    aioclient_mock.get(DE_STATION_URL, json=item)
    flow_id = await _start_single_country(hass, "germany")
    await hass.config_entries.flow.async_configure(flow_id, COLOGNE)
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": DE_NUMBER})
    assert result["data"]["available_sensors"] == ["0001"]
    assert "river_km" not in result["data"]["station_info"]["details"]


async def test_germany_flow_skips_configured_stations(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    MockConfigEntry(domain=DOMAIN, unique_id=f"{DOMAIN}_pegelonline_{DE_NUMBER}").add_to_hass(hass)
    aioclient_mock.get(PEGELONLINE_STATIONS_URL, json=[de_station_json()])
    flow_id = await _start_single_country(hass, "germany")
    result = await hass.config_entries.flow.async_configure(flow_id, COLOGNE)
    assert result["errors"] == {"base": "no_nearby_stations"}


async def test_germany_flow_cannot_connect(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(PEGELONLINE_STATIONS_URL, exc=aiohttp.ClientError("down"))
    flow_id = await _start_single_country(hass, "germany")
    result = await hass.config_entries.flow.async_configure(flow_id, COLOGNE)
    assert result["step_id"] == "germany"
    assert result["errors"] == {"base": "germany_unreachable"}


@pytest.mark.parametrize(
    ("mock", "errors"),
    [
        ({"status": 404}, {"station": "germany_station_not_found"}),
        ({"exc": aiohttp.ClientError("down")}, {"base": "germany_unreachable"}),
    ],
)
async def test_germany_station_errors_stay_on_the_step(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock: dict[str, Any],
    errors: dict[str, str],
) -> None:
    aioclient_mock.get(PEGELONLINE_STATIONS_URL, json=[de_station_json()])
    aioclient_mock.get(DE_STATION_URL, **mock)
    flow_id = await _start_single_country(hass, "germany")
    await hass.config_entries.flow.async_configure(flow_id, COLOGNE)
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": DE_NUMBER})
    assert result["step_id"] == "germany_station"
    assert result["errors"] == errors


async def test_germany_station_that_has_stopped_reporting_is_refused(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    silent = de_station_json()
    silent["timeseries"][1].pop("currentMeasurement")
    aioclient_mock.get(PEGELONLINE_STATIONS_URL, json=[de_station_json()])
    aioclient_mock.get(DE_STATION_URL, json=silent)
    flow_id = await _start_single_country(hass, "germany")
    await hass.config_entries.flow.async_configure(flow_id, COLOGNE)
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": DE_NUMBER})
    assert result["step_id"] == "germany_station"
    assert result["errors"] == {"station": "germany_station_silent"}


# --- Poland (IMGW-PIB) -----------------------------------------------------------------------

PRZEWOZNIKI = {CONF_LOCATION: {"latitude": 51.53, "longitude": 14.82, CONF_RADIUS: 5000}}


async def test_poland_flow_creates_an_entry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    far = pl_station_json(id_stacji="2", stacja="Far away", lat="53.0", lon="20.0")
    aioclient_mock.get(IMGW_BASE_URL, json=[pl_station_json(), far])
    aioclient_mock.get(IMGW_STATION_URL.format(station=PL_REF), json=[pl_station_json()])
    flow_id = await _start_single_country(hass, "poland")
    result = await hass.config_entries.flow.async_configure(flow_id, PRZEWOZNIKI)
    assert result["step_id"] == "poland_station"
    # The station outside the radius is not listed
    options = result["data_schema"].schema["station"].config["options"]
    assert [o["value"] for o in options] == [PL_REF]
    assert "Skroda" in options[0]["label"]

    result = await hass.config_entries.flow.async_configure(flow_id, {"station": PL_REF})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Przewoźniki"
    data = result["data"]
    assert data["source"] == "imgw"
    assert data["available_sensors"] == ["0001", "discharge"]
    assert data["station_info"]["levels"] == {"warning": 3.0, "alarm": 3.4}
    assert data["station_info"]["details"] == {"river": "Skroda", "voivodeship": "lubuskie"}
    assert result["result"].unique_id == f"{DOMAIN}_imgw_{PL_REF}"


async def test_poland_flow_without_flow(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    item = pl_station_json(przeplyw=None)
    aioclient_mock.get(IMGW_BASE_URL, json=[item])
    aioclient_mock.get(IMGW_STATION_URL.format(station=PL_REF), json=[item])
    flow_id = await _start_single_country(hass, "poland")
    await hass.config_entries.flow.async_configure(flow_id, PRZEWOZNIKI)
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": PL_REF})
    assert result["data"]["available_sensors"] == ["0001"]


async def test_poland_flow_adds_the_extra_measurements_the_station_has(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    item = pl_station_json(
        temperatura_wody="4.5",
        temperatura_wody_data_pomiaru="2026-10-19 18:10:00",
        zjawisko_lodowe="0",
        zjawisko_lodowe_data_pomiaru="2026-10-19 08:00:00",
    )
    aioclient_mock.get(IMGW_BASE_URL, json=[item])
    aioclient_mock.get(IMGW_STATION_URL.format(station=PL_REF), json=[item])
    flow_id = await _start_single_country(hass, "poland")
    await hass.config_entries.flow.async_configure(flow_id, PRZEWOZNIKI)
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": PL_REF})
    assert result["data"]["available_sensors"] == [
        "0001",
        "discharge",
        "water_temperature",
        "ice_cover",
    ]


async def test_poland_flow_nothing_nearby(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(IMGW_BASE_URL, json=[pl_station_json()])
    flow_id = await _start_single_country(hass, "poland")
    far = {CONF_LOCATION: {"latitude": 0.0, "longitude": 0.0, CONF_RADIUS: 1000}}
    result = await hass.config_entries.flow.async_configure(flow_id, far)
    assert result["errors"] == {"base": "no_nearby_stations"}


async def test_poland_flow_cannot_connect(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(IMGW_BASE_URL, exc=aiohttp.ClientError("down"))
    flow_id = await _start_single_country(hass, "poland")
    result = await hass.config_entries.flow.async_configure(flow_id, PRZEWOZNIKI)
    assert result["step_id"] == "poland"
    assert result["errors"] == {"base": "poland_unreachable"}


@pytest.mark.parametrize(
    ("mock", "errors"),
    [
        ({"status": 404}, {"station": "poland_station_not_found"}),
        ({"exc": aiohttp.ClientError("down")}, {"base": "poland_unreachable"}),
        ({"json": [pl_station_json(stan_wody=None)]}, {"station": "poland_station_silent"}),
    ],
)
async def test_poland_station_errors_stay_on_the_step(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock: dict[str, Any],
    errors: dict[str, str],
) -> None:
    aioclient_mock.get(IMGW_BASE_URL, json=[pl_station_json()])
    aioclient_mock.get(IMGW_STATION_URL.format(station=PL_REF), **mock)
    flow_id = await _start_single_country(hass, "poland")
    await hass.config_entries.flow.async_configure(flow_id, PRZEWOZNIKI)
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": PL_REF})
    assert result["step_id"] == "poland_station"
    assert result["errors"] == errors
