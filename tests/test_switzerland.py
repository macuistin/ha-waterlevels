"""Tests for Switzerland, read from the FOEN's hydrological data through Existenz."""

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
    EXISTENZ_URL,
    SUBENTRY_STATION,
)
from custom_components.water_levels.countries.switzerland.api import (
    ExistenzApi,
    parse_latest,
    parse_stations,
)
from custom_components.water_levels.country import station_coordinators

pytestmark = pytest.mark.usefixtures("real_countries")

LOCATIONS_URL = f"{EXISTENZ_URL}/locations"
LATEST_URL = f"{EXISTENZ_URL}/latest"
LOCATIONS = {
    "payload": {
        "2135": {
            "details": {
                "name": "Basel",
                "water-body-name": "Rhein",
                "water-body-type": "river",
                "lat": 47.56,
                "lon": 7.59,
            }
        },
        "2004": {"details": {"name": "Murten", "lat": 46.93, "lon": 7.11}},
        "9": {"details": {"name": "No position", "lat": None, "lon": 7.0}},
        "8": {"name": "No details"},
        "junk": "junk",
    }
}
# 18:10 UTC, as the tests' time is 18:30
T = int(datetime(2026, 10, 19, 18, 10, tzinfo=UTC).timestamp())
LATEST = {
    "payload": [
        {"timestamp": T, "loc": "2135", "par": "height", "val": 501.93},
        {"timestamp": T, "loc": "2135", "par": "height_abs", "val": 3.1},
        {"timestamp": T, "loc": "2135", "par": "flow_ls", "val": 5000.0},
        {"timestamp": T, "loc": "2135", "par": "flow", "val": 78.15},
        {"timestamp": T, "loc": "2135", "par": "temperature", "val": 8.12},
        {"timestamp": T, "loc": "2135", "par": "oxygen", "val": 10.5},
        {"timestamp": T, "loc": "2135", "par": "acidity", "val": 8.0},
        {"timestamp": T, "loc": "2135", "par": "conductivity", "val": 350.0},
        {"timestamp": T, "loc": "2135", "par": "turbidity", "val": 3.0},
        {"timestamp": T, "loc": "2004", "par": "flow_ls", "val": 2500.0},
        {"timestamp": T, "loc": "2004", "par": "height_abs", "val": 1.5},
        {"timestamp": T, "loc": "2004", "par": "height_abs", "val": None},
        {"timestamp": T, "loc": "7", "par": "temperature", "val": 5.0},
        {"timestamp": "x", "loc": "2135", "par": "flow", "val": 1.0},
        {"timestamp": T, "loc": "", "par": "flow", "val": 1.0},
        "junk",
    ]
}


def _entry(hass: HomeAssistant, sensors: list[str] | None = None) -> Any:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Switzerland",
        unique_id="country_ch",
        data={CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY, CONF_SOURCE: "ch"},
        subentries_data=[
            {
                "data": {
                    CONF_STATION: "2135",
                    CONF_STATION_NAME: "Basel",
                    CONF_AVAILABLE_SENSORS: sensors or ["0001", "discharge", "water_temperature"],
                    "latitude": 47.56,
                    "longitude": 7.59,
                },
                "subentry_type": SUBENTRY_STATION,
                "title": "Basel",
                "unique_id": "ch_2135",
            }
        ],
    )
    entry.add_to_hass(hass)
    return entry


def test_stations_need_a_position() -> None:
    stations = {s["station"]: s for s in parse_stations(LOCATIONS)}
    assert set(stations) == {"2135", "2004"}
    assert stations["2135"]["water_body"] == "Rhein"
    assert stations["2004"]["water_body"] == ""
    assert parse_stations(None) == []


def test_the_preferred_parameter_fills_each_sensor() -> None:
    latest = parse_latest(LATEST)
    basel = latest["2135"]
    # Height above sea level beats the staff gauge, and m³/s beats l/s
    assert basel["0001"].value == 501.93
    assert basel["discharge"].value == 78.15
    assert basel["water_temperature"].value == 8.12
    assert (basel["oxygen"].value, basel["ph"].value, basel["conductivity"].value) == (
        10.5,
        8.0,
        350.0,
    )
    # Turbidity's unit isn't known, so it is left out
    assert "turbidity" not in basel
    # A staff gauge reading and l/s are used where they are all there is
    murten = latest["2004"]
    assert murten["0001"].value == 1.5
    assert murten["discharge"].value == 2.5
    assert murten["0001"].time == datetime(2026, 10, 19, 18, 10, tzinfo=UTC)
    assert parse_latest(None) == {}


async def test_a_failed_request_is_a_waterlevel_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LOCATIONS_URL, status=500)
    with pytest.raises(WaterlevelError):
        await ExistenzApi(async_get_clientsession(hass)).stations()


async def test_a_station_needs_a_recent_height_or_flow(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LATEST_URL, json=LATEST)
    api = ExistenzApi(async_get_clientsession(hass))
    sensors = await api.sensors("2135", datetime(2026, 10, 19, 18, 30, tzinfo=UTC))
    assert sensors == [
        "0001",
        "discharge",
        "water_temperature",
        "oxygen",
        "ph",
        "conductivity",
    ]
    with pytest.raises(StationNotFound):
        await api.sensors("2135", datetime(2026, 12, 1, tzinfo=UTC))
    # A station with only a temperature has nothing to show
    with pytest.raises(StationNotFound):
        await api.sensors("7", datetime(2026, 10, 19, 18, 30, tzinfo=UTC))


async def test_a_station_shows_its_readings_and_the_attribution(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LATEST_URL, json=LATEST)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    level = hass.states.get("sensor.basel_water_level")
    assert level.state == "501.93"
    assert "FOEN" in level.attributes["attribution"]
    assert hass.states.get("sensor.basel_discharge").state == "78.15"
    assert hass.states.get("sensor.basel_water_temperature").state == "8.12"


async def test_a_failed_request_keeps_the_last_reading(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(LATEST_URL, json=LATEST)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    aioclient_mock.clear_requests()
    aioclient_mock.get(LATEST_URL, exc=aiohttp.ClientError("down"))
    frozen_now.tick(timedelta(minutes=15))
    await station_coordinators(entry)[0][1].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.basel_water_level").state == "501.93"


async def test_a_station_missing_from_the_feed_retries_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LATEST_URL, json={"payload": []})
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def _search(hass: HomeAssistant) -> Any:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "ch"})
    assert result["description_placeholders"]["licence"] == "FOEN terms of use"
    await hass.config_entries.flow.async_configure(result["flow_id"], {})
    area = {CONF_LOCATION: {"latitude": 47.5, "longitude": 7.6, CONF_RADIUS: 30000}}
    return await hass.config_entries.flow.async_configure(result["flow_id"], area)


async def test_a_station_is_added_from_a_search(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LOCATIONS_URL, json=LOCATIONS)
    aioclient_mock.get(LATEST_URL, json=LATEST)
    result = await _search(hass)
    options = result["data_schema"].schema["stations"].config["options"]
    assert [o["value"] for o in options] == ["2135"]

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["2135"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = result["result"].subentries.values()
    assert subentry.unique_id == "ch_2135"
    assert "0001" in subentry.data[CONF_AVAILABLE_SENSORS]
    assert subentry.data["station_info"]["details"] == {
        "water_body": "Rhein",
        "water_body_type": "river",
    }


async def test_a_station_with_no_recent_value_cannot_be_added(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LOCATIONS_URL, json=LOCATIONS)
    result = await _search(hass)
    aioclient_mock.get(LATEST_URL, json={"payload": []})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["2135"]}
    )
    assert result["errors"] == {"base": "station_no_data"}
