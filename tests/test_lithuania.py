"""Tests for Lithuania, read from the Lithuanian Hydrometeorological Service's open API."""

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
    LHMT_URL,
    SUBENTRY_STATION,
)
from custom_components.water_levels.countries.lithuania.api import (
    LhmtApi,
    parse_observations,
    parse_stations,
)
from custom_components.water_levels.country import station_coordinators

pytestmark = pytest.mark.usefixtures("real_countries")

STATIONS = [
    {
        "code": "anyksciu-vms",
        "name": "Anykščių VMS",
        "waterBody": "Šventoji",
        "coordinates": {"latitude": 55.52, "longitude": 25.09},
    },
    {
        "code": "bernatoniu-levuo-vms",
        "name": "Bernatonių VMS",
        "waterBody": "Lėvuo",
        "coordinates": {"latitude": 55.79, "longitude": 24.28},
    },
    {
        "code": "bernatoniu-sanziles-vms",
        "name": "Bernatonių VMS",
        "waterBody": "Sanžilės kanalas",
        "coordinates": {"latitude": 55.78, "longitude": 24.27},
    },
    {"code": "no-position", "name": "Nowhere VMS", "coordinates": None},
    {"code": "bad-position", "name": "Bad", "coordinates": {"latitude": "a", "longitude": 1}},
    {"name": "No code", "coordinates": {"latitude": 55.0, "longitude": 24.0}},
    "junk",
]
OBSERVATIONS = {
    "station": STATIONS[0],
    "observations": [
        {"observationTimeUtc": "2026-10-19 15:00:00", "waterLevel": 26.3, "waterTemperature": 8.1},
        {"observationTimeUtc": "2026-10-19 16:00:00", "waterLevel": 28.0, "waterTemperature": 8.1},
        {"observationTimeUtc": "2026-10-19 17:00:00", "waterLevel": 30.5, "waterTemperature": 8.2},
        {"observationTimeUtc": "2026-10-19 18:00:00", "waterLevel": 33.0, "waterTemperature": None},
        {"observationTimeUtc": "bad", "waterLevel": 1},
        {"observationTimeUtc": "2026-10-19 19:00:00", "waterLevel": "x", "waterTemperature": True},
        "junk",
    ],
}
ICE = {
    "observations": [
        {"observationTimeUtc": "2026-10-19 18:00:00", "waterLevel": 40.0, "waterTemperature": None}
    ]
}
STATION_URL = f"{LHMT_URL}/anyksciu-vms/observations/measured/latest"


def _entry(hass: HomeAssistant, sensors: list[str] | None = None) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Lithuania",
        unique_id="country_lt",
        data={CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY, CONF_SOURCE: "lt"},
        subentries_data=[
            {
                "data": {
                    CONF_STATION: "anyksciu-vms",
                    CONF_STATION_NAME: "Anykščių",
                    CONF_AVAILABLE_SENSORS: sensors or ["0001", "water_temperature"],
                    "latitude": 55.52,
                    "longitude": 25.09,
                },
                "subentry_type": SUBENTRY_STATION,
                "title": "Anykščių",
                "unique_id": "lt_anyksciu-vms",
            }
        ],
    )
    entry.add_to_hass(hass)
    return entry


# --- Parsing ------------------------------------------------------------------------------


def test_stations_lose_the_gauge_suffix_and_repeated_names_get_their_water() -> None:
    stations = {s["station"]: s for s in parse_stations(STATIONS)}
    assert set(stations) == {"anyksciu-vms", "bernatoniu-levuo-vms", "bernatoniu-sanziles-vms"}
    assert stations["anyksciu-vms"]["name"] == "Anykščių"
    assert stations["anyksciu-vms"]["river"] == "Šventoji"
    assert stations["bernatoniu-levuo-vms"]["name"] == "Bernatonių (Lėvuo)"
    assert stations["bernatoniu-sanziles-vms"]["name"] == "Bernatonių (Sanžilės kanalas)"
    assert parse_stations({"not": "a list"}) == []


def test_levels_are_in_metres_and_the_ice_has_no_temperature() -> None:
    series = parse_observations(OBSERVATIONS)
    assert [r.value for r in series["level"]] == [0.263, 0.28, 0.305, 0.33]
    assert series["level"][-1].time == datetime(2026, 10, 19, 18, 0, tzinfo=UTC)
    # A missing, boolean or text value is skipped
    assert [r.value for r in series["temperature"]] == [8.1, 8.1, 8.2]
    assert parse_observations(ICE)["temperature"] == []
    assert parse_observations(None) == {"level": [], "temperature": []}


# --- The client ---------------------------------------------------------------------------


async def test_a_failed_request_is_a_waterlevel_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LHMT_URL, status=500)
    with pytest.raises(WaterlevelError):
        await LhmtApi(async_get_clientsession(hass)).stations()


async def test_a_station_needs_a_recent_level(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(STATION_URL, json=OBSERVATIONS)
    api = LhmtApi(async_get_clientsession(hass))
    now = datetime(2026, 10, 19, 19, 30, tzinfo=UTC)
    assert await api.sensors("anyksciu-vms", now) == ["0001", "water_temperature"]
    with pytest.raises(StationNotFound):
        await api.sensors("anyksciu-vms", datetime(2026, 11, 30, tzinfo=UTC))
    aioclient_mock.get(f"{LHMT_URL}/empty/observations/measured/latest", json={"observations": []})
    with pytest.raises(StationNotFound):
        await api.sensors("empty", now)
    aioclient_mock.clear_requests()
    aioclient_mock.get(STATION_URL, json=ICE)
    assert await api.sensors("anyksciu-vms", now) == ["0001"]


# --- A Lithuanian station -----------------------------------------------------------------


async def test_a_station_shows_its_readings_and_trend(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(STATION_URL, json=OBSERVATIONS)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    level = hass.states.get("sensor.anyksciu_water_level")
    assert level.state == "0.33"
    assert level.attributes["last_reported"] == "2026-10-19T18:00:00+00:00"
    # The newest temperature is the one from 17:00, as the 18:00 one is missing
    assert hass.states.get("sensor.anyksciu_water_temperature").state == "8.2"
    assert station_coordinators(entry)[0][1].data["trend_rate"] > 0
    # LHMT publishes no flood levels, so the stage waits for the user's thresholds
    assert hass.states.get("sensor.anyksciu_flood_stage").state == "unknown"


async def test_a_station_without_a_temperature_has_no_temperature_sensor(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(STATION_URL, json=ICE)
    entry = _entry(hass, sensors=["0001"])
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.anyksciu_water_level").state == "0.4"
    assert hass.states.get("sensor.anyksciu_water_temperature") is None


async def test_a_failed_request_keeps_the_last_reading(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(STATION_URL, json=OBSERVATIONS)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    aioclient_mock.clear_requests()
    aioclient_mock.get(STATION_URL, exc=aiohttp.ClientError("down"))
    frozen_now.tick(timedelta(minutes=30))
    await station_coordinators(entry)[0][1].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.anyksciu_water_level").state == "0.33"


async def test_a_station_that_cannot_be_read_retries_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(STATION_URL, status=500)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


# --- Adding a Lithuanian station ----------------------------------------------------------


async def _search(hass: HomeAssistant) -> Any:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "lt"})
    assert result["description_placeholders"]["licence"] == "CC BY-SA 4.0"
    await hass.config_entries.flow.async_configure(result["flow_id"], {})
    area = {CONF_LOCATION: {"latitude": 55.5, "longitude": 24.8, CONF_RADIUS: 60000}}
    return await hass.config_entries.flow.async_configure(result["flow_id"], area)


async def test_a_station_is_added_from_a_search(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LHMT_URL, json=STATIONS)
    aioclient_mock.get(STATION_URL, json=OBSERVATIONS)
    result = await _search(hass)
    options = result["data_schema"].schema["stations"].config["options"]
    assert next(o["value"] for o in options) == "anyksciu-vms"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["anyksciu-vms"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = result["result"].subentries.values()
    assert subentry.unique_id == "lt_anyksciu-vms"
    assert subentry.data[CONF_AVAILABLE_SENSORS] == ["0001", "water_temperature"]
    assert subentry.data["station_info"]["details"] == {"water_body": "Šventoji"}


async def test_a_station_with_no_recent_level_cannot_be_added(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LHMT_URL, json=STATIONS)
    result = await _search(hass)
    aioclient_mock.get(STATION_URL, json={"observations": []})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["anyksciu-vms"]}
    )
    assert result["errors"] == {"base": "station_no_data"}
