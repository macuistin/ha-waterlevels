"""Tests for Colombia, read from IDEAM's river levels on the national open data portal."""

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
    IDEAM_URL,
    SUBENTRY_STATION,
)
from custom_components.water_levels.countries.colombia.api import (
    IdeamApi,
    parse_levels,
    parse_stations,
    station_name,
)
from custom_components.water_levels.country import station_coordinators

pytestmark = pytest.mark.usefixtures("real_countries")

STATIONS = [
    {
        "codigoestacion": "0026177030",
        "nombreestacion": "LA VIRGINIA - AUT [26177030]",
        "latitud": "4.8925",
        "longitud": "-75.882694444",
        "departamento": "Risaralda",
        "municipio": "La Virginia",
        "zonahidrografica": "Cauca",
        "last": "2026-10-19T12:00:00.000",
    },
    {
        "codigoestacion": "0023067070",
        "nombreestacion": "VILLETA [23067070]",
        "latitud": "5.0",
        "longitud": "-74.4",
        "last": "bad",
    },
    {"codigoestacion": "1", "nombreestacion": "No position", "latitud": "", "longitud": "-74"},
    {"nombreestacion": "No code"},
    "junk",
]
# IDEAM's times are read as Colombian time (UTC-5), so 12:00 is 17:00 UTC
LEVELS = [
    {"fechaobservacion": "2026-10-19T12:00:00.000", "valorobservado": "15.7", "unidadmedida": "mt"},
    {"fechaobservacion": "2026-10-19T10:00:00.000", "valorobservado": "15.3", "unidadmedida": "M"},
    {"fechaobservacion": "2026-10-19T11:00:00.000", "valorobservado": "15.5", "unidadmedida": "mt"},
    {"fechaobservacion": "2026-10-19T09:00:00.000", "valorobservado": "15.0", "unidadmedida": "mt"},
    {"fechaobservacion": "2026-10-19T12:10:00.000", "valorobservado": "-999", "unidadmedida": "mt"},
    {"fechaobservacion": "2026-10-19T12:20:00.000", "valorobservado": "9", "unidadmedida": "cm"},
    {"fechaobservacion": "2026-10-19T12:30:00.000", "valorobservado": "x", "unidadmedida": "mt"},
    {"fechaobservacion": "bad", "valorobservado": "1", "unidadmedida": "mt"},
    "junk",
]


def _entry(hass: HomeAssistant, station: str = "0026177030") -> Any:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Colombia",
        unique_id="country_ideam",
        data={CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY, CONF_SOURCE: "ideam"},
        subentries_data=[
            {
                "data": {
                    CONF_STATION: station,
                    CONF_STATION_NAME: "La Virginia - Aut",
                    CONF_AVAILABLE_SENSORS: ["0001"],
                    "latitude": 4.89,
                    "longitude": -75.88,
                },
                "subentry_type": SUBENTRY_STATION,
                "title": "La Virginia - Aut",
                "unique_id": f"ideam_{station}",
            }
        ],
    )
    entry.add_to_hass(hass)
    return entry


def test_the_code_is_taken_off_the_name() -> None:
    assert station_name("LA VIRGINIA - AUT [26177030]") == "La Virginia - Aut"
    assert station_name(None) == ""


def test_stations_need_a_position() -> None:
    stations = {s["station"]: s for s in parse_stations(STATIONS)}
    assert set(stations) == {"0026177030", "0023067070"}
    virginia = stations["0026177030"]
    assert virginia["name"] == "La Virginia - Aut"
    assert (virginia["department"], virginia["zone"]) == ("Risaralda", "Cauca")
    assert virginia["last"] == datetime(2026, 10, 19, 17, 0, tzinfo=UTC)
    assert stations["0023067070"]["last"] is None
    assert parse_stations(None) == []


def test_levels_are_oldest_first_and_faults_are_left_out() -> None:
    levels = parse_levels(LEVELS)
    assert [r.value for r in levels] == [15.0, 15.3, 15.5, 15.7]
    assert levels[-1].time == datetime(2026, 10, 19, 17, 0, tzinfo=UTC)
    assert parse_levels(None) == []


async def test_a_failed_request_is_a_waterlevel_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(IDEAM_URL, status=500)
    with pytest.raises(WaterlevelError):
        await IdeamApi(async_get_clientsession(hass)).stations()


async def test_the_station_list_is_asked_for_in_local_time(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(IDEAM_URL, json=STATIONS)
    assert len(await IdeamApi(async_get_clientsession(hass)).stations()) == 2
    # 18:30 UTC a week earlier is 13:30 in Colombia
    assert (
        "fechaobservacion > '2026-10-12T13:30:00'"
        in aioclient_mock.mock_calls[0][1].query["$where"]
    )


async def test_a_station_needs_a_recent_level(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(IDEAM_URL, json=LEVELS)
    api = IdeamApi(async_get_clientsession(hass))
    await api.check("0026177030", datetime(2026, 10, 19, 18, 30, tzinfo=UTC))
    aioclient_mock.clear_requests()
    aioclient_mock.get(IDEAM_URL, json=[])
    with pytest.raises(StationNotFound):
        await api.check("0026177030", datetime(2026, 10, 19, 18, 30, tzinfo=UTC))


async def test_a_station_shows_its_readings_and_the_attribution(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(IDEAM_URL, json=LEVELS)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    level = hass.states.get("sensor.la_virginia_aut_water_level")
    assert level.state == "15.7"
    assert "IDEAM" in level.attributes["attribution"]
    assert "not validated" in level.attributes["attribution"]
    # Rising 0.7 m in 3 hours
    assert hass.states.get("sensor.la_virginia_aut_water_level_trend").state == "0.23"
    # The portal is a day or two behind, so a reading stays fresh for three days
    assert station_coordinators(entry)[0][1].stale_after == timedelta(hours=72)


async def test_a_failed_request_keeps_the_last_reading(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(IDEAM_URL, json=LEVELS)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    aioclient_mock.clear_requests()
    aioclient_mock.get(IDEAM_URL, exc=aiohttp.ClientError("down"))
    frozen_now.tick(timedelta(hours=3))
    await station_coordinators(entry)[0][1].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.la_virginia_aut_water_level").state == "15.7"


async def test_a_station_with_no_readings_retries_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(IDEAM_URL, json=[])
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def _search(hass: HomeAssistant) -> Any:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "ideam"})
    assert (
        result["description_placeholders"]["licence"]
        == "Creative Commons Attribution-ShareAlike 4.0"
    )
    await hass.config_entries.flow.async_configure(result["flow_id"], {})
    area = {CONF_LOCATION: {"latitude": 4.9, "longitude": -75.9, CONF_RADIUS: 100000}}
    return await hass.config_entries.flow.async_configure(result["flow_id"], area)


async def test_a_station_is_added_from_a_search(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(IDEAM_URL, json=STATIONS)
    result = await _search(hass)
    options = result["data_schema"].schema["stations"].config["options"]
    assert "0026177030" in {o["value"] for o in options}

    aioclient_mock.clear_requests()
    aioclient_mock.get(IDEAM_URL, json=LEVELS)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["0026177030"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = result["result"].subentries.values()
    assert subentry.unique_id == "ideam_0026177030"
    assert subentry.data["station_info"]["details"] == {
        "department": "Risaralda",
        "municipality": "La Virginia",
        "hydrographic_zone": "Cauca",
    }


async def test_a_station_with_no_recent_value_cannot_be_added(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(IDEAM_URL, json=STATIONS)
    result = await _search(hass)
    aioclient_mock.clear_requests()
    aioclient_mock.get(IDEAM_URL, json=[])
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["0026177030"]}
    )
    assert result["errors"] == {"base": "station_no_data"}
