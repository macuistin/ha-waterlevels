"""Tests for Sweden, read from SMHI's open hydrological observations."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import aiohttp
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_LOCATION, CONF_RADIUS
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.water_levels.api import StationNotFound, WaterlevelError
from custom_components.water_levels.const import (
    CONF_AVAILABLE_SENSORS,
    CONF_ENTRY_KIND,
    CONF_SOURCE,
    CONF_STATION,
    CONF_STATION_NAME,
    DOMAIN,
    ENTRY_KIND_COUNTRY,
    SMHI_URL,
    SUBENTRY_STATION,
)
from custom_components.water_levels.countries.sweden.api import (
    SmhiApi,
    parse_readings,
    parse_stations,
)
from custom_components.water_levels.country import station_coordinators

pytestmark = pytest.mark.usefixtures("real_countries")

LIST_URL = f"{SMHI_URL}/parameter/2.json"
DATA_URL = f"{SMHI_URL}/parameter/2/station/2357/period/latest-day/data.json"
STATIONS = {
    "station": [
        {
            "key": "2357",
            "name": "ABISKO",
            "active": True,
            "latitude": 68.1936,
            "longitude": 19.9859,
            "catchmentName": "TORNEÄLVEN",
        },
        {
            "key": "2358",
            "name": "ÅKERSTRÖMMEN",
            "active": True,
            "latitude": 59.0,
            "longitude": 15.0,
        },
        {"key": "1", "name": "CLOSED", "active": False, "latitude": 60.0, "longitude": 15.0},
        {"key": "2", "name": "NO POSITION", "active": True, "latitude": None, "longitude": 1.0},
        {"key": "", "name": "NO KEY", "active": True, "latitude": 60.0, "longitude": 15.0},
        "junk",
    ]
}
# 18:00 and 18:15 UTC on the tests' date, 19 October 2026
T1 = int(datetime(2026, 10, 19, 18, 0, tzinfo=UTC).timestamp() * 1000)
READINGS = {
    "value": [
        {"date": T1 + 900_000, "value": 40.8, "quality": "O"},
        {"date": T1, "value": 40.5, "quality": "O"},
        {"date": T1 - 900_000, "value": None},
        {"date": "x", "value": 1.0},
        "junk",
    ]
}


def _entry(hass: HomeAssistant) -> Any:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Sweden",
        unique_id="country_se",
        data={CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY, CONF_SOURCE: "se"},
        subentries_data=[
            {
                "data": {
                    CONF_STATION: "2357",
                    CONF_STATION_NAME: "Abisko",
                    CONF_AVAILABLE_SENSORS: ["discharge"],
                    "latitude": 68.19,
                    "longitude": 19.99,
                },
                "subentry_type": SUBENTRY_STATION,
                "title": "Abisko",
                "unique_id": "se_2357",
            }
        ],
    )
    entry.add_to_hass(hass)
    return entry


def test_only_active_stations_with_a_position_are_listed() -> None:
    stations = {s["station"]: s for s in parse_stations(STATIONS)}
    assert set(stations) == {"2357", "2358"}
    assert stations["2357"]["name"] == "Abisko"
    assert stations["2357"]["river"] == "Torneälven"
    assert stations["2358"]["name"] == "Åkerströmmen"
    assert parse_stations(None) == []


def test_readings_are_in_order_and_skip_bad_values() -> None:
    readings = parse_readings(READINGS)
    assert [r.value for r in readings] == [40.5, 40.8]
    assert readings[-1].time == datetime(2026, 10, 19, 18, 15, tzinfo=UTC)
    assert parse_readings(None) == []


async def test_a_failed_request_is_a_waterlevel_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LIST_URL, status=500)
    with pytest.raises(WaterlevelError):
        await SmhiApi(async_get_clientsession(hass)).stations()


async def test_a_station_needs_a_recent_reading(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(DATA_URL, json=READINGS)
    api = SmhiApi(async_get_clientsession(hass))
    await api.check("2357", datetime(2026, 10, 19, 18, 30, tzinfo=UTC))
    with pytest.raises(StationNotFound):
        await api.check("2357", datetime(2026, 12, 1, tzinfo=UTC))
    aioclient_mock.clear_requests()
    aioclient_mock.get(DATA_URL, json={"value": []})
    with pytest.raises(StationNotFound):
        await api.check("2357", datetime(2026, 10, 19, tzinfo=UTC))


async def test_a_station_shows_its_discharge_with_the_attribution(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(DATA_URL, json=READINGS)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    flow = hass.states.get("sensor.abisko_discharge")
    assert flow.state == "40.8"
    assert "SMHI" in flow.attributes["attribution"]
    assert hass.states.get("sensor.abisko_water_level") is None


async def test_a_failed_request_keeps_the_last_reading(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(DATA_URL, json=READINGS)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    aioclient_mock.clear_requests()
    aioclient_mock.get(DATA_URL, exc=aiohttp.ClientError("down"))
    frozen_now.tick(timedelta(minutes=15))
    await station_coordinators(entry)[0][1].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.abisko_discharge").state == "40.8"


async def test_a_station_that_cannot_be_read_retries_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(DATA_URL, status=500)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def _search(hass: HomeAssistant) -> Any:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "se"})
    assert result["description_placeholders"]["licence"] == "CC BY 4.0"
    await hass.config_entries.flow.async_configure(result["flow_id"], {})
    area = {CONF_LOCATION: {"latitude": 68.2, "longitude": 20.0, CONF_RADIUS: 30000}}
    return await hass.config_entries.flow.async_configure(result["flow_id"], area)


async def test_a_station_is_added_from_a_search(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LIST_URL, json=STATIONS)
    aioclient_mock.get(DATA_URL, json=READINGS)
    result = await _search(hass)
    options = result["data_schema"].schema["stations"].config["options"]
    assert [o["value"] for o in options] == ["2357"]

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["2357"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = result["result"].subentries.values()
    assert subentry.unique_id == "se_2357"
    assert subentry.data[CONF_AVAILABLE_SENSORS] == ["discharge"]
    assert subentry.data["station_info"]["details"] == {"catchment": "Torneälven"}


async def test_a_station_with_no_recent_reading_cannot_be_added(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LIST_URL, json=STATIONS)
    result = await _search(hass)
    aioclient_mock.get(DATA_URL, json={"value": []})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["2357"]}
    )
    assert result["errors"] == {"base": "station_no_data"}
