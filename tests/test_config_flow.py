"""Tests for the Waterlevel.ie config flow."""

from __future__ import annotations

from typing import Any

import aiohttp
from homeassistant import config_entries
from homeassistant.config_entries import ConfigSubentry
from homeassistant.const import CONF_LOCATION, CONF_RADIUS
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.water_levels.config_flow import normalize_station
from custom_components.water_levels.const import (
    DOMAIN,
    EA_LATEST_URL,
    EA_STATION_URL,
    EA_STATIONS_URL,
    GEOJSON_URL,
)
from custom_components.water_levels.migration import async_migrate_station_entries

from .common import country_entry, start_add_station, start_station_settings, station
from .test_england import LEVEL, MEASURES, SCALE, _entry, _reading, station_json
from .test_sepa import LOCATION as SEPA_LOCATION, STATIONS as SEPA_STATIONS, _url as sepa_url

pytestmark = pytest.mark.usefixtures("mock_setup_entry")


def _added(result: dict[str, Any]) -> ConfigSubentry:
    """The station a finished flow created with its country's entry."""
    (subentry,) = result["result"].subentries.values()
    return subentry


def _other_country(hass: HomeAssistant, source: str, ref: str) -> None:
    """A station with the same reference in another country, which hides nothing."""
    country_entry(hass, {"station": ref, "station_name": "Elsewhere"}, source=source)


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
    assert result["menu_options"] == ["anywhere", "country"]


async def test_ireland_offers_the_ways_to_find_a_station(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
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
        result["flow_id"], {"next_step_id": "country"}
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
    # The country's entry is created with the station as its first subentry
    assert result["title"] == "Ireland"
    assert result["data"] == {"source": "opw"}
    assert result["result"].unique_id == "country_opw"
    assert result["result"].version == 2
    station = _added(result)
    assert station.title == "Graiguenamanagh Upper"
    assert station.unique_id == "14029"
    assert station.subentry_type == "station"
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
    }


async def test_station_number_invalid_then_valid(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_station(aioclient_mock)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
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
    for sensor in ("0001", "0011", "OD", "0002", "0003", "0014"):
        aioclient_mock.get(f"https://waterlevel.ie/data/day/99999_{sensor}.csv", status=404)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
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
    country_entry(hass, {"station": "14029", "station_name": "Graiguenamanagh"})
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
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
    ireland = country_entry(hass, {"station": "14019", "station_name": "Levitstown"})

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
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
    # Ireland is already added, so the station joins it and the flow says so
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "station_added"
    assert result["description_placeholders"] == {
        "station": "Graiguenamanagh",
        "country": "Ireland",
    }
    # The river picker's name wins over the station page title
    assert [item.title for item in ireland.subentries.values()] == [
        "Levitstown",
        "Graiguenamanagh",
    ]
    assert station(ireland, 1).unique_id == "14029"


async def test_river_list_unreachable_aborts(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get("https://waterlevel.ie/group/list/", exc=aiohttp.ClientError())
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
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
        result["flow_id"], {"next_step_id": "country"}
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
        result["flow_id"], {"next_step_id": "country"}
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
    for sensor in ("0001", "0011", "OD", "0002", "0003", "0014"):
        aioclient_mock.get(
            f"https://waterlevel.ie/data/day/14029_{sensor}.csv", exc=aiohttp.ClientError()
        )
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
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
        result["flow_id"], {"next_step_id": "country"}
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
    _other_country(hass, "sepa", "01041")
    ireland = country_entry(hass, {"station": "01041", "station_name": "Sandy Mills"})

    result = await _start_nearby(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "nearby"
    location = next(key for key in result["data_schema"].schema if key == "location")
    assert location.default() == {"latitude": 52.55, "longitude": -6.97, "radius": 15000}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"location": {"latitude": 52.55, "longitude": -6.97, "radius": 500000}},
    )
    assert result["step_id"] == "pick"
    options = result["data_schema"].schema["station"].config["options"]
    assert [o["value"] for o in options] == ["opw:14029", "opw:14019"]
    assert options[0]["label"] == "Graiguenamanagh (14029), 1.8 km"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"station": "opw:14029"}
    )
    # Ireland is already added, so the station joins it
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "station_added"
    assert [item.unique_id for item in ireland.subentries.values()] == ["01041", "14029"]


async def test_nearby_station_error_stays_on_step(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get("https://waterlevel.ie/geojson/latest/", json=LATEST_STATIONS)
    aioclient_mock.get("https://waterlevel.ie/0000014029/", exc=aiohttp.ClientError())
    for sensor in ("0001", "0011", "OD", "0002", "0003", "0014"):
        aioclient_mock.get(
            f"https://waterlevel.ie/data/day/14029_{sensor}.csv", exc=aiohttp.ClientError()
        )
    result = await _start_nearby(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"location": {"latitude": 52.55, "longitude": -6.97, "radius": 15000}},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"station": "opw:14029"}
    )
    assert result["step_id"] == "pick"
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
        result["flow_id"], {"next_step_id": "country"}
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
    assert result["step_id"] == "pick"
    # The station outside the radius is not listed
    options = result["data_schema"].schema["station"].config["options"]
    assert [o["value"] for o in options] == ["ea:3400TH"]
    assert "River Thames" in options[0]["label"]

    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "ea:3400TH"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "England"
    assert result["result"].unique_id == "country_ea"
    added = _added(result)
    assert added.title == "Kingston"
    assert added.unique_id == "ea_3400TH"
    assert added.data["source"] == "ea"
    assert added.data["available_sensors"] == ["0001", "discharge"]
    assert added.data["level_measure"] == LEVEL
    assert added.data["station_info"]["levels"] == SCALE


async def test_england_flow_without_flow_or_catchment(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, mock_setup_entry: Any
) -> None:
    plain = station_json(measures=MEASURES[:2], catchmentName=None, riverName=None)
    aioclient_mock.get(EA_STATIONS_URL, json={"items": [plain]})
    aioclient_mock.get(EA_STATION_URL.format(ref="3400TH"), json={"items": plain})
    _mock_ea_latest(aioclient_mock)
    flow_id = await _start_england(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, LOCATION)
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "ea:3400TH"})
    assert _added(result).data["available_sensors"] == ["0001"]
    assert _added(result).data["station_info"]["details"] == {"status": "active"}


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
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "ea:3400TH"})
    assert result["step_id"] == "pick"
    assert result["errors"] == errors


async def test_england_station_that_has_stopped_reporting_is_refused(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(EA_STATIONS_URL, json={"items": [station_json()]})
    aioclient_mock.get(EA_STATION_URL.format(ref="3400TH"), json={"items": station_json()})
    _mock_ea_latest(aioclient_mock, "SOME-OTHER-MEASURE")
    flow_id = await _start_england(hass)
    await hass.config_entries.flow.async_configure(flow_id, LOCATION)
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "ea:3400TH"})
    assert result["step_id"] == "pick"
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
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "ea:3400TH"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert _added(result).data["level_measure"] == LEVEL


# --- Scotland (SEPA) ---------------------------------------------------------------------


async def _start_scotland(hass: HomeAssistant) -> str:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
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
    assert result["step_id"] == "pick"
    options = result["data_schema"].schema["station"].config["options"]
    assert [o["value"] for o in options] == ["sepa:234253"]
    assert "Helmsdale" in options[0]["label"]

    aioclient_mock.clear_requests()
    aioclient_mock.get(
        sepa_url("getTimeseriesList"), json=[["ts_id", "station_no"], ["57759010", "234253"]]
    )
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "sepa:234253"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Scotland"
    assert result["result"].unique_id == "country_sepa"
    assert _added(result).title == "Kilphedir"
    assert _added(result).data["source"] == "sepa"
    assert _added(result).data["level_ts"] == "57759010"
    assert _added(result).unique_id == "sepa_234253"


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
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "sepa:234253"})
    assert result["step_id"] == "pick"
    assert result["errors"] == errors


# --- Anywhere: all three countries from one location -------------------------------------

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
    return result["flow_id"]


async def test_anywhere_lists_every_country_closest_first(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_all_countries(aioclient_mock)
    flow_id = await _start_anywhere(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    assert result["step_id"] == "pick"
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


async def test_anywhere_creates_an_irish_entry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_all_countries(aioclient_mock)
    _mock_station(aioclient_mock)
    flow_id = await _start_anywhere(hass)
    await hass.config_entries.flow.async_configure(flow_id, EVERYWHERE)
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "opw:14029"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == "country_opw"
    assert _added(result).unique_id == "14029"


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
    assert result["title"] == "England"
    assert result["data"] == {"source": "ea"}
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
    assert result["title"] == "Scotland"
    assert result["data"] == {"source": "sepa"}
    assert _added(result).unique_id == "sepa_234253"


async def test_anywhere_skips_a_country_that_is_down(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_all_countries(aioclient_mock)
    aioclient_mock.clear_requests()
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
    assert result["step_id"] == "pick"
    assert result["errors"] == {"station": "england_station_not_found"}


# --- Only the countries a search reaches are asked ----------------------------------------


async def test_search_does_not_ask_a_country_out_of_reach(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    # Kingston upon Thames with 5 km: in England, far from Ireland and Scotland
    aioclient_mock.get(EA_STATIONS_URL, json={"items": [station_json()]})
    flow_id = await _start_anywhere(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, LOCATION)
    assert result["step_id"] == "pick"
    options = result["data_schema"].schema["station"].config["options"]
    # One country searched, so the labels don't name it
    assert [option["value"] for option in options] == ["ea:3400TH"]
    assert not options[0]["label"].endswith("England")
    assert [str(call[1]).split("?")[0] for call in aioclient_mock.mock_calls] == [EA_STATIONS_URL]


async def test_a_country_search_out_of_its_reach_finds_nothing(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    flow_id = await _start_scotland(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, LOCATION)
    assert result["step_id"] == "scotland"
    assert result["errors"] == {"base": "no_nearby_stations"}
    assert not aioclient_mock.mock_calls


# --- A country's Add station button -------------------------------------------------------


async def test_add_station_to_ireland(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    ireland = country_entry(hass, {"station": "14019", "station_name": "Levitstown"})
    _mock_station(aioclient_mock)
    result = await start_add_station(hass, ireland)
    # Ireland's own ways to find a station
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "ireland"
    assert result["menu_options"] == ["nearby", "river", "station_number"]
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"next_step_id": "station_number"}
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"station": "14029"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Graiguenamanagh Upper"
    assert result["unique_id"] == "14029"
    assert [item.unique_id for item in ireland.subentries.values()] == ["14019", "14029"]
    assert station(ireland, 1).data["available_sensors"][0] == "0001"


async def test_add_station_refuses_one_already_added(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    ireland = country_entry(hass, {"station": "14029", "station_name": "Graiguenamanagh"})
    result = await start_add_station(hass, ireland)
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"next_step_id": "station_number"}
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"station": "14029"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_add_station_to_england(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    england = _entry(hass)
    await async_migrate_station_entries(hass)
    other = station_json(stationReference="2200TH", label="Teddington")
    aioclient_mock.get(EA_STATIONS_URL, json={"items": [station_json(), other]})
    aioclient_mock.get(EA_STATION_URL.format(ref="2200TH"), json={"items": other})
    _mock_ea_latest(aioclient_mock)
    result = await start_add_station(hass, england)
    # England is searched by location straight away
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "england"
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], LOCATION)
    assert result["step_id"] == "pick"
    options = result["data_schema"].schema["station"].config["options"]
    assert [option["value"] for option in options] == ["ea:2200TH"]
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"station": "ea:2200TH"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["unique_id"] == "ea_2200TH"
    assert [item.unique_id for item in england.subentries.values()] == ["ea_3400TH", "ea_2200TH"]


async def test_add_station_to_scotland(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    scotland = country_entry(hass, {"station": "1", "station_name": "Elsewhere"}, source="sepa")
    aioclient_mock.get(sepa_url("getStationList"), json=SEPA_STATIONS)
    result = await start_add_station(hass, scotland)
    assert result["step_id"] == "scotland"
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], SEPA_LOCATION)
    aioclient_mock.get(
        sepa_url("getTimeseriesList"), json=[["ts_id", "station_no"], ["57759010", "234253"]]
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"station": "sepa:234253"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Kilphedir"
    assert result["unique_id"] == "sepa_234253"


async def test_the_add_button_adds_to_a_country_that_exists(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The integration's own Add button works for a country that is already there."""
    england = country_entry(hass, {"station": "1", "station_name": "Elsewhere"}, source="ea")
    aioclient_mock.get(EA_STATIONS_URL, json={"items": [station_json()]})
    aioclient_mock.get(EA_STATION_URL.format(ref="3400TH"), json={"items": station_json()})
    _mock_ea_latest(aioclient_mock)
    flow_id = await _start_england(hass)
    await hass.config_entries.flow.async_configure(flow_id, LOCATION)
    result = await hass.config_entries.flow.async_configure(flow_id, {"station": "ea:3400TH"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "station_added"
    assert result["description_placeholders"] == {"station": "Kingston", "country": "England"}
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1
    assert station(england, 1).unique_id == "ea_3400TH"


async def test_station_settings_open_on_reconfigure(hass: HomeAssistant) -> None:
    ireland = country_entry(
        hass, {"station": "14029", "station_name": "Graiguenamanagh", "stale_hours": 12}
    )
    result = await start_station_settings(hass, ireland)
    assert result["step_id"] == "reconfigure"
    defaults = {str(key): key.default() for key in result["data_schema"].schema}
    assert defaults["stale_hours"] == 12
