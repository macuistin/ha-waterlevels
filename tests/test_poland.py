"""Tests for Polish stations, read from IMGW-PIB's public data."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import aiohttp
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.water_levels.api import StationNotFound, WaterlevelError
from custom_components.water_levels.const import (
    DOMAIN,
    IMGW_ATTRIBUTION,
    IMGW_BASE_URL,
    IMGW_STATION_URL,
)
from custom_components.water_levels.imgw_api import ImgwApi, parse_station, parse_stations
from custom_components.water_levels.thresholds import imgw_alarm_thresholds

REF = "151140030"
STATION_URL = IMGW_STATION_URL.format(station=REF)


def station_json(**changes: Any) -> dict[str, Any]:
    """A station as IMGW sends it: every value is a string, and the level is in centimetres."""
    station: dict[str, Any] = {
        "id_stacji": REF,
        "stacja": "Przewoźniki",
        "rzeka": "Skroda",
        "wojewodztwo": "lubuskie",
        "lon": "14.8217",
        "lat": "51.5253",
        "stan_alarmowy": "340",
        "stan_ostrzegawczy": "300",
        "stan_wody": "229",
        "stan_wody_data_pomiaru": "2026-10-19 18:00:00",
        "przeplyw": "0.07",
        "przeplyw_data": "2026-10-19 18:00:00",
    }
    return {**station, **changes}


def _mock_api(aioclient_mock: AiohttpClientMocker, station: dict[str, Any] | None = None) -> None:
    aioclient_mock.clear_requests()
    aioclient_mock.get(STATION_URL, json=[station or station_json()])


def _entry(hass: HomeAssistant, **data: Any) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=f"{DOMAIN}_imgw_{REF}",
        title="Przewoźniki",
        data={
            "source": "imgw",
            "station": REF,
            "station_name": "Przewoźniki",
            "available_sensors": ["0001", "discharge"],
            "latitude": 51.5253,
            "longitude": 14.8217,
            "station_info": {
                "details": {"river": "Skroda", "voivodeship": "lubuskie"},
                "levels": {"warning": 3.0, "alarm": 3.4},
            },
            **data,
        },
    )
    entry.add_to_hass(hass)
    return entry


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


# --- parsing ---------------------------------------------------------------------------


def test_parse_station_converts_the_level_to_metres() -> None:
    station = parse_station(station_json())
    assert station is not None
    assert (station["station"], station["name"], station["river"]) == (REF, "Przewoźniki", "Skroda")
    assert station["levels"] == {"warning": 3.0, "alarm": 3.4}
    assert station["level"].value == 2.29
    # IMGW's timestamps are read as UTC
    assert station["level"].time.isoformat() == "2026-10-19T18:00:00+00:00"
    assert station["flow"].value == 0.07


def test_parse_station_without_levels_or_flow() -> None:
    station = parse_station(
        station_json(
            stan_alarmowy=None,
            stan_ostrzegawczy="0",
            przeplyw=None,
            rzeka="-",
            stan_wody_data_pomiaru="soon",
        )
    )
    assert station is not None
    assert station["levels"] == {}
    assert station["flow"] is None
    assert station["level"] is None
    assert station["river"] == ""


@pytest.mark.parametrize(
    "item",
    [
        "junk",
        station_json(id_stacji=""),
        station_json(lat=None),
        station_json(lon="east"),
        station_json(lat=True),
    ],
)
def test_parse_station_skips_unusable_stations(item: object) -> None:
    assert parse_station(item) is None


def test_parse_station_defaults_the_name() -> None:
    station = parse_station(station_json(stacja=None))
    assert station is not None
    assert station["name"] == f"Station {REF}"


def test_parse_stations_leaves_out_stations_with_no_level() -> None:
    silent = station_json(id_stacji="2", stan_wody=None)
    assert [s["station"] for s in parse_stations([station_json(), silent, {}])] == [REF]
    assert parse_stations({"status": False}) == []


# --- thresholds ------------------------------------------------------------------------


def test_warning_and_alarm_levels_set_watch_and_alert() -> None:
    assert imgw_alarm_thresholds({"warning": 3.0, "alarm": 3.4}) == {
        "watch": 3.0,
        "alert": 3.4,
        "serious": None,
    }


@pytest.mark.parametrize(
    "levels", [{}, {"warning": 3.0}, {"alarm": 3.4}, {"warning": 3.4, "alarm": 3.4}]
)
def test_incomplete_levels_give_no_thresholds(levels: dict[str, float]) -> None:
    assert imgw_alarm_thresholds(levels) is None


# --- the client ------------------------------------------------------------------------


async def test_api_errors(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    api = ImgwApi(async_get_clientsession(hass))
    aioclient_mock.get(
        STATION_URL, json={"status": False, "message": "Station could not be found"}, status=404
    )
    with pytest.raises(StationNotFound):
        await api.station(REF)
    aioclient_mock.clear_requests()
    aioclient_mock.get(STATION_URL, json=[])
    with pytest.raises(StationNotFound):
        await api.station(REF)
    aioclient_mock.clear_requests()
    aioclient_mock.get(STATION_URL, exc=aiohttp.ClientError("down"))
    with pytest.raises(WaterlevelError):
        await api.station(REF)
    aioclient_mock.clear_requests()
    aioclient_mock.get(IMGW_BASE_URL, json=[station_json()])
    assert [s["station"] for s in await api.stations()] == [REF]


# --- the integration -------------------------------------------------------------------


async def test_setup_creates_a_device_with_the_same_entity_names(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    device_registry: dr.DeviceRegistry,
) -> None:
    _mock_api(aioclient_mock)
    entry = _entry(hass)
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED

    (device,) = dr.async_entries_for_config_entry(device_registry, entry.entry_id)
    assert device.identifiers == {(DOMAIN, f"pl_{REF}")}
    assert device.manufacturer == "IMGW-PIB"
    assert device.model == "River gauge station"
    assert device.configuration_url == f"https://hydro.imgw.pl/#/station/hydro/{REF}"
    level = hass.states.get("sensor.przewozniki_water_level")
    assert level.state == "2.29"
    assert level.attributes["attribution"] == IMGW_ATTRIBUTION
    assert hass.states.get("sensor.przewozniki_discharge").state == "0.07"
    assert hass.states.get("sensor.przewozniki_flood_stage").state == "normal"
    assert hass.states.get("number.przewozniki_watch_level").state == "3.0"
    assert hass.states.get("number.przewozniki_alert_level").state == "3.4"
    # IMGW has no third level, so Serious waits for the user
    assert hass.states.get("number.przewozniki_serious_level").state == STATE_UNKNOWN
    info = hass.states.get("sensor.przewozniki_station_information")
    assert info.state == "alarm_levels"
    assert info.attributes["warning_level_m"] == 3.0
    assert info.attributes["alarm_level_m"] == 3.4
    assert info.attributes["voivodeship"] == "lubuskie"


async def test_flood_stage_follows_the_levels(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_api(aioclient_mock, station_json(stan_wody="320"))
    await _setup(hass, _entry(hass))
    assert hass.states.get("sensor.przewozniki_flood_stage").state == "watch"
    assert hass.states.get("binary_sensor.przewozniki_flood_alert").state == "on"


async def test_the_trend_is_worked_out_from_the_readings_seen(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now
) -> None:
    _mock_api(
        aioclient_mock, station_json(stan_wody="200", stan_wody_data_pomiaru="2026-10-19 16:00:00")
    )
    entry = _entry(hass)
    await _setup(hass, entry)
    assert hass.states.get("sensor.przewozniki_water_level_trend").state == STATE_UNKNOWN
    # One new reading an hour, 10 cm higher each time. The same reading twice counts once.
    for hour, level in ((17, "210"), (17, "210"), (18, "220")):
        _mock_api(
            aioclient_mock,
            station_json(stan_wody=level, stan_wody_data_pomiaru=f"2026-10-19 {hour}:00:00"),
        )
        frozen_now.tick(timedelta(minutes=15))
        await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert float(hass.states.get("sensor.przewozniki_water_level_trend").state) == pytest.approx(
        0.1
    )
    assert len(entry.runtime_data._history) == 3


async def test_station_without_flow(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker):
    _mock_api(aioclient_mock, station_json(przeplyw=None))
    await _setup(hass, _entry(hass, available_sensors=["0001"]))
    assert hass.states.get("sensor.przewozniki_discharge") is None
    assert hass.states.get("sensor.przewozniki_water_level").state == "2.29"


async def test_flow_missing_from_the_reply_is_unknown(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_api(aioclient_mock, station_json(przeplyw=None))
    await _setup(hass, _entry(hass))
    assert hass.states.get("sensor.przewozniki_discharge").state == STATE_UNKNOWN


async def test_station_without_levels_has_no_default_thresholds(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_api(aioclient_mock)
    await _setup(hass, _entry(hass, station_info={"details": {}, "levels": {}}))
    assert hass.states.get("sensor.przewozniki_station_information").state == "fallback"
    assert hass.states.get("sensor.przewozniki_flood_stage").state == STATE_UNKNOWN


async def test_nothing_ever_read_retries_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(STATION_URL, exc=aiohttp.ClientError("down"))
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
    assert hass.states.get("binary_sensor.przewozniki_data_stale").state == "off"

    aioclient_mock.clear_requests()
    aioclient_mock.get(STATION_URL, exc=aiohttp.ClientError("down"))
    frozen_now.tick(timedelta(hours=4))
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()

    level = hass.states.get("sensor.przewozniki_water_level")
    assert level.state == "2.29"
    assert level.attributes["last_reported"] == "2026-10-19T18:00:00+00:00"
    assert level.attributes["stale"] is True
    assert hass.states.get("binary_sensor.przewozniki_data_stale").state == "on"


async def test_poland_updates_every_15_minutes(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_api(aioclient_mock)
    entry = _entry(hass)
    await _setup(hass, entry)
    assert entry.runtime_data.update_interval == timedelta(minutes=15)
    assert not entry.runtime_data.supports_redetect
