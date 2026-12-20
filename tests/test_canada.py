"""Tests for Canadian stations, read from ECCC's hydrometric API."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import aiohttp
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_LOCATION, CONF_RADIUS, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.water_levels.api import StationNotFound, WaterlevelError
from custom_components.water_levels.const import (
    DOMAIN,
    ECCC_DAILY_URL,
    ECCC_REALTIME_URL,
    ECCC_STATIONS_URL,
)
from custom_components.water_levels.countries.canada.api import (
    EcccApi,
    parse_daily_means,
    parse_readings,
    parse_stations,
)

from .common import coordinator as station_coordinator, device as station_device, station

pytestmark = pytest.mark.usefixtures("real_countries")

STATION = "05BH004"
LOCATION = {CONF_LOCATION: {"latitude": 51.05, "longitude": -114.07, CONF_RADIUS: 20000}}


def _station(ref: str, name: str, lon: object, lat: object, **props: object) -> dict[str, Any]:
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [lon, lat]},
        "properties": {
            "STATION_NUMBER": ref,
            "STATION_NAME": name,
            "PROV_TERR_STATE_LOC": "AB",
            **props,
        },
    }


STATIONS = {
    "type": "FeatureCollection",
    "features": [
        _station(STATION, "BOW RIVER AT CALGARY", -114.05, 51.05, REAL_TIME=1),
        _station("05BH999", "Far away", -110.0, 55.0, REAL_TIME=1),
        _station("05BH005", "Not live", -114.0, 51.0, REAL_TIME=0),
        _station("", "No number", -114.0, 51.0),
        _station("05BH006", "No place", None, None),
        {"type": "Feature", "geometry": None, "properties": {"STATION_NUMBER": "X"}},
        {"type": "Feature", "properties": "junk"},
    ],
}


def _reading(time: str, level: object, discharge: object = None) -> dict[str, Any]:
    return {
        "type": "Feature",
        "geometry": None,
        "properties": {
            "STATION_NUMBER": STATION,
            "DATETIME": time,
            "LEVEL": level,
            "DISCHARGE": discharge,
        },
    }


def _readings(*rows: dict[str, Any]) -> dict[str, Any]:
    return {"type": "FeatureCollection", "features": list(rows)}


RECENT = _readings(
    _reading("2026-10-19T17:15:00+00:00", 0.90, 70.0),
    _reading("2026-10-19T17:30:00+00:00", 1.00, 71.0),
    _reading("2026-10-19T17:45:00+00:00", 1.10, 72.0),
    _reading("2026-10-19T18:00:00+00:00", 1.20, 73.0),
    _reading("2026-10-19T18:15:00+00:00", 1.30, 75.0),
)
NO_FLOW = _readings(_reading("2026-10-19T18:15:00+00:00", 1.30))
EMPTY = _readings()


def _mock_api(
    aioclient_mock: AiohttpClientMocker,
    readings: dict[str, Any] = RECENT,
    daily: dict[str, Any] | None = EMPTY,
) -> None:
    aioclient_mock.clear_requests()
    aioclient_mock.get(ECCC_REALTIME_URL, json=readings)
    # The station's daily record, for the suggested thresholds; None makes it fail
    if daily is None:
        aioclient_mock.get(ECCC_DAILY_URL, exc=aiohttp.ClientError("down"))
    else:
        aioclient_mock.get(ECCC_DAILY_URL, json=daily)


def _entry(hass: HomeAssistant, **data: Any) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=f"{DOMAIN}_eccc_{STATION}",
        title="Bow River At Calgary",
        data={
            "source": "eccc",
            "station": STATION,
            "station_name": "Bow River At Calgary",
            "available_sensors": ["0001", "discharge"],
            "latitude": 51.05,
            "longitude": -114.05,
            "station_info": {"details": {"province": "AB"}},
            "suggested_thresholds": {"watch": 1.5, "alert": 2.5, "serious": 3.5},
            **data,
        },
    )
    entry.add_to_hass(hass)
    return entry


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


# --- parsing ---------------------------------------------------------------------------


def test_parse_stations_skips_unusable_features() -> None:
    stations = parse_stations(STATIONS)
    assert [s["station"] for s in stations] == [STATION, "05BH999"]
    assert stations[0] == {
        "station": STATION,
        "name": "Bow River At Calgary",
        "latitude": 51.05,
        "longitude": -114.05,
        "river": "AB",
    }
    assert parse_stations({"features": "junk"}) == []
    assert parse_stations("junk") == []


def test_parse_stations_defaults_the_name_and_keeps_stations_without_a_real_time_flag() -> None:
    station = _station("05AA001", "", -114.0, 51.0)
    del station["properties"]["STATION_NAME"]
    (parsed,) = parse_stations({"features": [station]})
    assert parsed["name"] == "Station 05AA001"


def test_parse_readings_splits_level_and_discharge() -> None:
    payload = _readings(
        _reading("2026-10-19T18:15:00+00:00", 2.0, 8.0),
        _reading("2026-10-19T18:00:00+00:00", 1, None),
        _reading("2026-10-19T18:30:00+00:00", None, 9.0),
        _reading("2026-10-19T18:45:00+00:00", True, "x"),
        _reading("bad time", 5.0, 5.0),
    )
    series = parse_readings(payload)
    assert [r.value for r in series["level"]] == [1.0, 2.0]
    assert [r.value for r in series["discharge"]] == [8.0, 9.0]
    assert parse_readings("junk") == {"level": [], "discharge": []}


def test_parse_daily_means() -> None:
    payload = {
        "features": [
            {"properties": {"DATE": "2026-10-18", "LEVEL": 0.7}},
            {"properties": {"DATE": "2026-10-17", "LEVEL": 0.6}},
            {"properties": {"DATE": "2026-10-16", "LEVEL": None}},
            {"properties": {"DATE": "", "LEVEL": 1.0}},
        ]
    }
    assert [r.value for r in parse_daily_means(payload)] == [0.6, 0.7]


# --- the API ---------------------------------------------------------------------------


async def test_api_errors(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    api = EcccApi(async_get_clientsession(hass))
    since = datetime(2026, 10, 19, 12, tzinfo=UTC)
    aioclient_mock.get(ECCC_STATIONS_URL, status=503)
    with pytest.raises(WaterlevelError):
        await api.stations_in(-115, 50, -113, 52)
    aioclient_mock.get(ECCC_DAILY_URL, status=500)
    with pytest.raises(WaterlevelError):
        await api.daily_means(STATION)
    aioclient_mock.get(ECCC_REALTIME_URL, json=NO_FLOW)
    assert (await api.probe(STATION, since))["discharge"] == []
    aioclient_mock.clear_requests()
    aioclient_mock.get(ECCC_REALTIME_URL, json=EMPTY)
    with pytest.raises(StationNotFound):
        await api.probe(STATION, since)


async def test_api_sends_a_station_and_time_filter(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    api = EcccApi(async_get_clientsession(hass))
    aioclient_mock.get(ECCC_REALTIME_URL, json=RECENT)
    since = datetime(2026, 10, 19, 15, tzinfo=UTC)
    await api.readings_since(STATION, since)
    (_, url, _, _) = aioclient_mock.mock_calls[0]
    assert url.query["STATION_NUMBER"] == STATION
    assert url.query["datetime"] == "2026-10-19T15:00:00Z/.."


# --- setup and entities ----------------------------------------------------------------


async def test_setup_creates_a_device_with_the_same_entity_names(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    device_registry: dr.DeviceRegistry,
) -> None:
    _mock_api(aioclient_mock)
    entry = _entry(hass)
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED

    device = station_device(hass, f"eccc_{STATION}")
    assert device is not None
    assert device.manufacturer == "Environment and Climate Change Canada"
    assert device.model == "River gauge station"
    assert device.configuration_url == (
        f"https://wateroffice.ec.gc.ca/report/real_time_e.html?stn={STATION}"
    )

    assert hass.states.get("sensor.bow_river_at_calgary_water_level").state == "1.3"
    assert hass.states.get("sensor.bow_river_at_calgary_discharge").state == "75.0"
    assert hass.states.get("sensor.bow_river_at_calgary_flood_stage").state == "normal"
    assert hass.states.get("sensor.bow_river_at_calgary_station_information").state == "history"
    assert float(
        hass.states.get("sensor.bow_river_at_calgary_water_level_trend").state
    ) == pytest.approx(0.4, abs=0.01)


async def test_stations_update_every_15_minutes(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_api(aioclient_mock)
    entry = _entry(hass)
    await _setup(hass, entry)
    assert station_coordinator(entry).update_interval == timedelta(minutes=15)


async def test_station_without_flow(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker):
    _mock_api(aioclient_mock, NO_FLOW)
    await _setup(hass, _entry(hass, available_sensors=["0001"]))
    assert hass.states.get("sensor.bow_river_at_calgary_discharge") is None
    assert hass.states.get("sensor.bow_river_at_calgary_water_level").state == "1.3"


async def test_flow_missing_from_the_reply_is_unknown(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_api(aioclient_mock, NO_FLOW)
    await _setup(hass, _entry(hass))
    assert hass.states.get("sensor.bow_river_at_calgary_discharge").state == STATE_UNKNOWN


async def test_history_gives_the_thresholds_once(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    daily = {
        "features": [
            {
                "properties": {
                    "DATE": f"{2000 + i // 365}-{(i % 365) // 31 + 1:02d}-{(i % 31) + 1:02d}",
                    "LEVEL": 1 + i * 0.001,
                }
            }
            for i in range(400)
        ]
    }
    _mock_api(aioclient_mock, daily=daily)
    entry = _entry(hass)
    hass.config_entries.async_update_entry(
        entry, data={k: v for k, v in entry.data.items() if k != "suggested_thresholds"}
    )
    await _setup(hass, entry)
    assert set(station(entry).data["suggested_thresholds"]) >= {"watch", "alert", "serious"}
    assert hass.states.get("sensor.bow_river_at_calgary_station_information").state == "history"


async def test_history_failure_is_retried_next_time(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_api(aioclient_mock, daily=None)
    entry = _entry(hass)
    hass.config_entries.async_update_entry(
        entry, data={k: v for k, v in entry.data.items() if k != "suggested_thresholds"}
    )
    await _setup(hass, entry)
    assert "suggested_thresholds" not in station(entry).data
    assert hass.states.get("sensor.bow_river_at_calgary_station_information").state == "fallback"


async def test_no_history_leaves_the_flood_entities_unknown(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_api(aioclient_mock)
    await _setup(hass, _entry(hass, suggested_thresholds={}))
    assert hass.states.get("sensor.bow_river_at_calgary_flood_stage").state == STATE_UNKNOWN


async def test_nothing_ever_read_retries_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(ECCC_REALTIME_URL, exc=aiohttp.ClientError("down"))
    entry = _entry(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_keeps_last_reading_and_flags_stale_through_an_outage(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now
) -> None:
    _mock_api(aioclient_mock)
    entry = _entry(hass)
    await _setup(hass, entry)
    assert hass.states.get("binary_sensor.bow_river_at_calgary_data_stale").state == "off"

    aioclient_mock.clear_requests()
    aioclient_mock.get(ECCC_REALTIME_URL, exc=aiohttp.ClientError("down"))
    frozen_now.tick(timedelta(hours=4))
    await station_coordinator(entry).async_refresh()
    await hass.async_block_till_done()

    level = hass.states.get("sensor.bow_river_at_calgary_water_level")
    assert level.state == "1.3"
    assert level.attributes["stale"] is True
    assert hass.states.get("sensor.bow_river_at_calgary_discharge").state == "75.0"
    assert hass.states.get("binary_sensor.bow_river_at_calgary_data_stale").state == "on"


async def test_options_default_to_15_minutes(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_api(aioclient_mock)
    entry = _entry(hass)
    await _setup(hass, entry)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    schema = {str(key): key for key in result["data_schema"].schema}
    assert schema["scan_interval"].default() == 15
    assert "redetect_sensors" not in schema
