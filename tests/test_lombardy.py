"""Tests for Lombardy, read from ARPA Lombardia's open data."""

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
    ARPAL_SENSORS_URL,
    ARPAL_VALUES_URL,
    CONF_AVAILABLE_SENSORS,
    CONF_ENTRY_KIND,
    CONF_SERIES,
    CONF_SOURCE,
    CONF_STATION,
    CONF_STATION_NAME,
    DOMAIN,
    ENTRY_KIND_COUNTRY,
    SUBENTRY_STATION,
)
from custom_components.water_levels.countries.lombardy.api import (
    ArpalApi,
    parse_stations,
    parse_values,
)
from custom_components.water_levels.country import station_coordinators

pytestmark = pytest.mark.usefixtures("real_countries")


def _sensor(
    sensor: str, kind: str, station: str, name: str, storico: str = "N", **extra: str
) -> dict[str, str]:
    return {
        "idsensore": sensor,
        "tipologia": kind,
        "idstazione": station,
        "nomestazione": name,
        "storico": storico,
        "provincia": "BG",
        "quota": "178",
        "lat": "45.6478",
        "lng": "9.9161",
        **extra,
    }


SENSORS = [
    _sensor("8143", "Livello Idrometrico", "10", "Capriolo SP12"),
    _sensor("22078", "Portata fiume", "10", "Capriolo SP12"),
    _sensor("9087", "Livello Idrometrico", "11", "Cavaria", provincia="", quota="x"),
    _sensor("5", "Livello Idrometrico", "12", "Retired", storico="S"),
    _sensor("6", "Precipitazione", "13", "Rain gauge"),
    _sensor("7", "Livello Idrometrico", "14", "No position", lat="", lng=""),
    _sensor("8", "Livello Idrometrico", "", "No station"),
    "junk",
]
# The portal's times are CET, so 19:20 is 18:20 UTC, ten minutes before the tests' 18:30 UTC
VALUES = [
    {"idsensore": "8143", "data": "2026-10-19T19:10:00.000", "valore": "100", "stato": "VA"},
    {"idsensore": "8143", "data": "2026-10-19T19:20:00.000", "valore": "110", "stato": "VA"},
    {"idsensore": "8143", "data": "2026-10-19T19:00:00.000", "valore": "90", "stato": "VA"},
    {"idsensore": "8143", "data": "2026-10-19T18:30:00.000", "valore": "70", "stato": "VA"},
    {"idsensore": "8143", "data": "2026-10-19T19:30:00.000", "valore": "-999", "stato": "NA"},
    {"idsensore": "22078", "data": "2026-10-19T19:20:00.000", "valore": "12.5", "stato": "VA"},
    {"idsensore": "9087", "data": "2026-10-19T19:20:00.000", "valore": "x", "stato": "VA"},
    {"idsensore": "9087", "data": "bad", "valore": "5", "stato": "VA"},
    {"idsensore": "999", "data": "2026-10-19T19:20:00.000", "valore": "5", "stato": "VA"},
    "junk",
]
FACTORS = {"8143": ("0001", 0.01), "22078": ("discharge", 1.0), "9087": ("0001", 0.01)}


def _entry(hass: HomeAssistant, series: dict[str, str] | None = None) -> Any:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Lombardy",
        unique_id="country_arpal",
        data={CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY, CONF_SOURCE: "arpal"},
        subentries_data=[
            {
                "data": {
                    CONF_STATION: "10",
                    CONF_STATION_NAME: "Capriolo SP12",
                    CONF_AVAILABLE_SENSORS: ["0001", "discharge"],
                    CONF_SERIES: series or {"0001": "8143", "discharge": "22078"},
                    "latitude": 45.65,
                    "longitude": 9.92,
                },
                "subentry_type": SUBENTRY_STATION,
                "title": "Capriolo SP12",
                "unique_id": "arpal_10",
            }
        ],
    )
    entry.add_to_hass(hass)
    return entry


def test_stations_join_their_level_and_discharge_sensors() -> None:
    stations = {s["station"]: s for s in parse_stations(SENSORS)}
    assert set(stations) == {"10", "11"}
    capriolo = stations["10"]
    assert capriolo["series"] == {"0001": "8143", "discharge": "22078"}
    assert (capriolo["name"], capriolo["province"], capriolo["elevation"]) == (
        "Capriolo SP12",
        "BG",
        178.0,
    )
    assert stations["11"]["elevation"] is None
    assert parse_stations(None) == []


def test_values_are_metres_and_utc_oldest_first() -> None:
    values = parse_values(VALUES, FACTORS)
    assert [r.value for r in values["8143"]] == [0.7, 0.9, 1.0, 1.1]
    assert values["8143"][-1].time == datetime(2026, 10, 19, 18, 20, tzinfo=UTC)
    assert values["22078"][0].value == 12.5
    # A value that isn't valid, a number or a time, and a sensor we don't know are left out
    assert "9087" not in values
    assert "999" not in values
    assert parse_values(None, FACTORS) == {}


async def test_the_station_list_is_one_request(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(ARPAL_SENSORS_URL, json=SENSORS)
    api = ArpalApi(async_get_clientsession(hass))
    assert len(await api.stations()) == 2
    assert len(aioclient_mock.mock_calls) == 1


async def test_the_values_are_asked_for_in_cet(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(ARPAL_SENSORS_URL, json=SENSORS)
    aioclient_mock.get(ARPAL_VALUES_URL, json=VALUES)
    values = await ArpalApi(async_get_clientsession(hass)).latest()
    assert set(values) == {"8143", "22078"}
    query = aioclient_mock.mock_calls[-1][1].query["$where"]
    # 18:30 UTC less six hours is 12:30 UTC, which is 13:30 CET
    assert "data > '2026-10-19T13:30:00'" in query
    assert "'8143'" in query


async def test_a_failed_request_is_a_waterlevel_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(ARPAL_SENSORS_URL, status=500)
    with pytest.raises(WaterlevelError):
        await ArpalApi(async_get_clientsession(hass)).stations()


async def test_a_station_needs_a_recent_level_or_flow(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    station = {"station": "10", "series": {"0001": "8143", "discharge": "22078"}}
    aioclient_mock.get(
        ARPAL_VALUES_URL,
        json=[{"idsensore": "22078", "last": "2026-10-19T19:20:00.000"}, "junk"],
    )
    api = ArpalApi(async_get_clientsession(hass))
    assert await api.check(station, datetime(2026, 10, 19, 18, 30, tzinfo=UTC)) == ["discharge"]
    aioclient_mock.clear_requests()
    aioclient_mock.get(ARPAL_VALUES_URL, json=[])
    with pytest.raises(StationNotFound):
        await api.check(station, datetime(2026, 10, 19, 18, 30, tzinfo=UTC))


async def test_a_station_shows_its_readings_and_the_attribution(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(ARPAL_SENSORS_URL, json=SENSORS)
    aioclient_mock.get(ARPAL_VALUES_URL, json=VALUES)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    level = hass.states.get("sensor.capriolo_sp12_water_level")
    assert level.state == "1.1"
    assert "ARPA Lombardia" in level.attributes["attribution"]
    assert hass.states.get("sensor.capriolo_sp12_discharge").state == "12.5"
    # Rising from 0.7 to 1.1 m in 50 minutes
    assert hass.states.get("sensor.capriolo_sp12_water_level_trend").state != "unknown"


async def test_a_failed_request_keeps_the_last_reading(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(ARPAL_SENSORS_URL, json=SENSORS)
    aioclient_mock.get(ARPAL_VALUES_URL, json=VALUES)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    aioclient_mock.clear_requests()
    aioclient_mock.get(ARPAL_VALUES_URL, exc=aiohttp.ClientError("down"))
    frozen_now.tick(timedelta(minutes=15))
    await station_coordinators(entry)[0][1].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.capriolo_sp12_water_level").state == "1.1"


async def test_a_station_with_no_readings_retries_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(ARPAL_SENSORS_URL, json=SENSORS)
    aioclient_mock.get(ARPAL_VALUES_URL, json=[])
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def _search(hass: HomeAssistant) -> Any:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "arpal"})
    assert result["description_placeholders"]["licence"] == "Creative Commons CC0 1.0"
    await hass.config_entries.flow.async_configure(result["flow_id"], {})
    area = {CONF_LOCATION: {"latitude": 45.6, "longitude": 9.5, CONF_RADIUS: 100000}}
    return await hass.config_entries.flow.async_configure(result["flow_id"], area)


async def test_a_station_is_added_from_a_search(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(ARPAL_SENSORS_URL, json=SENSORS)
    result = await _search(hass)
    options = result["data_schema"].schema["stations"].config["options"]
    assert {o["value"] for o in options} == {"10", "11"}

    aioclient_mock.get(
        ARPAL_VALUES_URL,
        json=[
            {"idsensore": "8143", "last": "2026-10-19T19:20:00.000"},
            {"idsensore": "22078", "last": "2026-10-19T19:20:00.000"},
        ],
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"stations": ["10"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = result["result"].subentries.values()
    assert subentry.unique_id == "arpal_10"
    assert subentry.data[CONF_AVAILABLE_SENSORS] == ["0001", "discharge"]
    assert subentry.data[CONF_SERIES] == {"0001": "8143", "discharge": "22078"}
    assert subentry.data["station_info"]["details"] == {
        "province": "BG",
        "station_elevation_m": 178.0,
    }


async def test_a_station_with_no_recent_value_cannot_be_added(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(ARPAL_SENSORS_URL, json=SENSORS)
    result = await _search(hass)
    aioclient_mock.get(ARPAL_VALUES_URL, json=[])
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"stations": ["10"]})
    assert result["errors"] == {"base": "station_no_data"}
