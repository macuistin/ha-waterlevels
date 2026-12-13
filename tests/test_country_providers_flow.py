"""Adding stations in Germany, Poland and Canada through the shared country steps."""

from __future__ import annotations

from typing import Any

import aiohttp
from homeassistant.const import CONF_LOCATION, CONF_RADIUS
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.water_levels.const import (
    ECCC_REALTIME_URL,
    ECCC_STATIONS_URL,
    IMGW_BASE_URL,
    IMGW_STATION_URL,
    PEGELONLINE_STATIONS_URL,
)

from .test_canada import (
    EMPTY as CANADA_EMPTY,
    LOCATION as CANADA_LOCATION,
    RECENT as CANADA_RECENT,
    STATIONS as CANADA_STATIONS,
)
from .test_config_flow import _added, _start
from .test_germany import (
    NUMBER as DE_NUMBER,
    STATION_URL as DE_STATION_URL,
    station_json as de_station_json,
)
from .test_poland import REF as PL_REF, station_json as pl_station_json

pytestmark = pytest.mark.usefixtures("mock_setup_entry", "real_countries")

COLOGNE = {CONF_LOCATION: {"latitude": 50.94, "longitude": 6.96, CONF_RADIUS: 5000}}
PRZEWOZNIKI = {CONF_LOCATION: {"latitude": 51.53, "longitude": 14.82, CONF_RADIUS: 5000}}


async def _search(hass: HomeAssistant, country: str, location: dict[str, Any]) -> dict[str, Any]:
    """Pick a country and search an area: the list of stations, or the form with its error."""
    result = await _start(hass, country)
    assert result["step_id"] == "country_location"
    return await hass.config_entries.flow.async_configure(result["flow_id"], location)


async def _add(hass: HomeAssistant, result: dict[str, Any], ref: str) -> dict[str, Any]:
    assert result["step_id"] == "country_stations"
    return await hass.config_entries.flow.async_configure(result["flow_id"], {"stations": [ref]})


# --- Germany (PEGELONLINE) ---------------------------------------------------------------


async def test_germany_creates_the_country_and_its_station(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(PEGELONLINE_STATIONS_URL, json=[de_station_json()])
    aioclient_mock.get(DE_STATION_URL, json=de_station_json())
    result = await _search(hass, "pegelonline", COLOGNE)
    options = result["data_schema"].schema["stations"].config["options"]
    assert [o["value"] for o in options] == [DE_NUMBER]
    assert "Rhein" in options[0]["label"]

    result = await _add(hass, result, DE_NUMBER)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Germany"
    assert result["data"] == {"entry_kind": "country", "source": "pegelonline"}
    station = _added(result)
    assert station.title == "Köln, Rhein"
    assert station.unique_id == f"pegelonline_{DE_NUMBER}"
    # The test station also has a water temperature series
    assert station.data["available_sensors"] == ["0001", "discharge", "water_temperature"]
    assert station.data["station_info"]["levels"]["m_i"] == 6.2
    assert station.data["station_info"]["details"] == {
        "river": "Rhein",
        "agency": "STANDORT KÖLN",
        "river_km": 688.0,
    }


async def test_germany_without_flow_or_river_km(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    item = de_station_json(km=None)
    item["timeseries"] = [item["timeseries"][1]]
    aioclient_mock.get(PEGELONLINE_STATIONS_URL, json=[item])
    aioclient_mock.get(DE_STATION_URL, json=item)
    result = await _add(hass, await _search(hass, "pegelonline", COLOGNE), DE_NUMBER)
    station = _added(result)
    assert station.data["available_sensors"] == ["0001"]
    assert "river_km" not in station.data["station_info"]["details"]


async def test_germany_cannot_connect(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(PEGELONLINE_STATIONS_URL, exc=aiohttp.ClientError("down"))
    result = await _search(hass, "pegelonline", COLOGNE)
    assert result["step_id"] == "country_location"
    assert result["errors"] == {"base": "country_unreachable"}


async def test_germany_station_that_has_stopped_reporting_is_refused(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    silent = de_station_json()
    silent["timeseries"][1].pop("currentMeasurement")
    aioclient_mock.get(PEGELONLINE_STATIONS_URL, json=[de_station_json()])
    aioclient_mock.get(DE_STATION_URL, json=silent)
    result = await _add(hass, await _search(hass, "pegelonline", COLOGNE), DE_NUMBER)
    assert result["step_id"] == "country_stations"
    assert result["errors"] == {"base": "station_no_data"}


# --- Poland (IMGW-PIB) -------------------------------------------------------------------


async def test_poland_creates_the_country_and_its_station(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    far = pl_station_json(id_stacji="2", stacja="Far away", lat="53.0", lon="20.0")
    aioclient_mock.get(IMGW_BASE_URL, json=[pl_station_json(), far])
    aioclient_mock.get(IMGW_STATION_URL.format(station=PL_REF), json=[pl_station_json()])
    result = await _search(hass, "imgw", PRZEWOZNIKI)
    # The station outside the radius is not listed
    options = result["data_schema"].schema["stations"].config["options"]
    assert [o["value"] for o in options] == [PL_REF]
    assert "Skroda" in options[0]["label"]

    result = await _add(hass, result, PL_REF)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Poland"
    station = _added(result)
    assert station.unique_id == f"imgw_{PL_REF}"
    assert station.data["station_name"] == "Przewoźniki"
    assert station.data["available_sensors"] == ["0001", "discharge"]
    assert station.data["station_info"]["levels"] == {"warning": 3.0, "alarm": 3.4}
    assert station.data["station_info"]["details"] == {
        "river": "Skroda",
        "voivodeship": "lubuskie",
    }


async def test_poland_adds_the_extra_measurements_the_station_has(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    item = pl_station_json(
        przeplyw=None,
        temperatura_wody="4.5",
        temperatura_wody_data_pomiaru="2026-10-19 18:10:00",
        zjawisko_lodowe="0",
        zjawisko_lodowe_data_pomiaru="2026-10-19 08:00:00",
    )
    aioclient_mock.get(IMGW_BASE_URL, json=[item])
    aioclient_mock.get(IMGW_STATION_URL.format(station=PL_REF), json=[item])
    result = await _add(hass, await _search(hass, "imgw", PRZEWOZNIKI), PL_REF)
    assert _added(result).data["available_sensors"] == ["0001", "water_temperature", "ice_cover"]


async def test_poland_station_that_has_stopped_reporting_is_refused(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(IMGW_BASE_URL, json=[pl_station_json()])
    aioclient_mock.get(
        IMGW_STATION_URL.format(station=PL_REF), json=[pl_station_json(stan_wody=None)]
    )
    result = await _add(hass, await _search(hass, "imgw", PRZEWOZNIKI), PL_REF)
    assert result["errors"] == {"base": "station_no_data"}


# --- Canada (ECCC) -----------------------------------------------------------------------


async def test_canada_creates_the_country_and_its_station(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(ECCC_STATIONS_URL, json=CANADA_STATIONS)
    result = await _search(hass, "eccc", CANADA_LOCATION)
    options = result["data_schema"].schema["stations"].config["options"]
    assert [o["value"] for o in options] == ["05BH004"]
    # The search asks only for stations inside the box around the location
    bbox = aioclient_mock.mock_calls[0][1].query["bbox"].split(",")
    assert float(bbox[0]) < -114.07 < float(bbox[2])
    assert float(bbox[1]) < 51.05 < float(bbox[3])

    aioclient_mock.get(ECCC_REALTIME_URL, json=CANADA_RECENT)
    result = await _add(hass, result, "05BH004")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Canada"
    station = _added(result)
    assert station.unique_id == "eccc_05BH004"
    assert station.data["station_name"] == "Bow River At Calgary"
    assert station.data["available_sensors"] == ["0001", "discharge"]


async def test_canada_station_with_no_recent_level_is_refused(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(ECCC_STATIONS_URL, json=CANADA_STATIONS)
    result = await _search(hass, "eccc", CANADA_LOCATION)
    aioclient_mock.get(ECCC_REALTIME_URL, json=CANADA_EMPTY)
    result = await _add(hass, result, "05BH004")
    assert result["errors"] == {"base": "station_no_data"}
