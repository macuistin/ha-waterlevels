"""Tests for Flanders, read from Waterinfo's KiWIS download service."""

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
    CONF_SERIES,
    CONF_SOURCE,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    DOMAIN,
    ENTRY_KIND_COUNTRY,
    SUBENTRY_STATION,
    WATERINFO_URL,
)
from custom_components.water_levels.countries.flanders.api import (
    WaterinfoApi,
    choose_series,
    parse_stations,
    parse_thresholds,
    parse_values,
)
from custom_components.water_levels.countries.flanders.coordinator import alarm_thresholds
from custom_components.water_levels.country import station_coordinators

pytestmark = pytest.mark.usefixtures("real_countries")

NOW = datetime(2026, 10, 19, 18, 30, tzinfo=UTC)
LIST_URL = f"{WATERINFO_URL}?request=getTimeseriesList"
VALUES_URL = f"{WATERINFO_URL}?request=getTimeseriesValues"
LAYER_URL = f"{WATERINFO_URL}?request=getTimeseriesValueLayer"
HEADER = [
    "station_no",
    "station_name",
    "ts_id",
    "station_latitude",
    "station_longitude",
    "parametertype_name",
    "stationparameter_name",
    "ts_unitsymbol",
    "from",
    "to",
]
RECENT = "2026-10-19T20:15:00.000+02:00"
OLD = "2026-08-01T10:00:00.000+02:00"
HUNSELBEEK = ("L07_286", " Sint-Katarina-Lombeek/Hunselbeek ", "50.8765", "4.1567")


def _row(
    station: tuple[str, str, str, str],
    ts_id: str,
    kind: str,
    name: str,
    unit: str,
    to: str = RECENT,
) -> list[str]:
    return [station[0], station[1], ts_id, station[2], station[3], kind, name, unit, OLD, to]


STATIONS = [
    HEADER,
    _row(HUNSELBEEK, "63071042", "H", "H", "m"),
    _row(HUNSELBEEK, "68262042", "Q", "Q", "m³/s"),
    _row(HUNSELBEEK, "37855042", "WT", "Tw", "°C"),
    # The downstream level is kept as a sensor of its own when the level is upstream
    _row(("K10_551", "Ravels/Pompstation/Kijkverdriet", "51.4", "5.0"), "1", "H", "Hopw", "m"),
    _row(("K10_551", "Ravels/Pompstation/Kijkverdriet", "51.4", "5.0"), "2", "H", "Hafw", "m"),
    # No level, an old level, no position, and rows that aren't stations
    _row(("Q1", "Discharge only", "51.0", "4.0"), "3", "Q", "Q", "m³/s"),
    _row(("OLD", "Old gauge", "51.0", "4.0"), "4", "H", "H", "m", OLD),
    _row(("NOPOS", "No position", "x", "4.0"), "5", "H", "H", "m"),
    _row(("NOID", "No id", "51.0", "4.0"), "x", "H", "H", "m"),
    _row(("NODATE", "No date", "51.0", "4.0"), "6", "H", "H", "m", ""),
    "junk",
]
LEVELS = [
    {
        "ts_id": "63071042",
        "data": [
            ["2026-10-19T19:30:00.000+02:00", 15.0],
            ["2026-10-19T19:45:00.000+02:00", 15.1],
            ["2026-10-19T20:00:00.000+02:00", 15.2],
            ["2026-10-19T20:15:00.000+02:00", 15.3],
            ["2026-10-19T20:30:00.000+02:00", None],
            ["junk", 1],
        ],
    },
    {"ts_id": "68262042", "data": [["2026-10-19T20:15:00.000+02:00", 0.069]]},
    {"ts_id": "37855042", "data": []},
]
THRESHOLD_LIST = [
    ["ts_id", "ts_name", "ts_unitsymbol"],
    ["1", "DrempelPrewaak", "m"],
    ["2", "DrempelWaak", "m"],
    ["3", "DrempelPrealarm", "m"],
    ["4", "DrempelAlarm", "m"],
    ["5", "DrempelAlarm", "m³/s"],
    ["6", "DrempelDN1.O", "m"],
]
THRESHOLD_VALUES = [
    {"ts_id": 1, "ts_value": 17.2, "timestamp": "2026-10-15T12:00:00.000+02:00"},
    # Last set in 2014: no longer in use
    {"ts_id": 2, "ts_value": 16.0, "timestamp": "2014-09-09T08:00:00.000+02:00"},
    {"ts_id": 3, "ts_value": 17.45, "timestamp": "2026-10-15T12:00:00.000+02:00"},
    {"ts_id": 4, "ts_value": 17.55, "timestamp": "2026-10-15T12:00:00.000+02:00"},
    {"ts_id": 5, "ts_value": 9.0, "timestamp": "2026-10-15T12:00:00.000+02:00"},
    {"ts_id": 6, "ts_value": 9.0, "timestamp": "2026-10-15T12:00:00.000+02:00"},
    {"ts_id": 7, "ts_value": 1.0, "timestamp": "2026-10-15T12:00:00.000+02:00"},
    {"ts_id": 4, "ts_value": None, "timestamp": "2026-10-15T12:00:00.000+02:00"},
    {"ts_id": "x"},
    "junk",
]
SERIES = {"0001": 63071042, "discharge": 68262042, "water_temperature": 37855042}


def _entry(hass: HomeAssistant, info: dict[str, Any] | None = None) -> Any:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Flanders",
        unique_id="country_vmm",
        data={CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY, CONF_SOURCE: "vmm"},
        subentries_data=[
            {
                "data": {
                    CONF_STATION: "L07_286",
                    CONF_STATION_NAME: "Sint-Katarina-Lombeek/Hunselbeek",
                    CONF_AVAILABLE_SENSORS: ["0001", "discharge"],
                    CONF_SERIES: SERIES,
                    CONF_STATION_INFO: info or {},
                    "latitude": 50.8765,
                    "longitude": 4.1567,
                },
                "subentry_type": SUBENTRY_STATION,
                "title": "Sint-Katarina-Lombeek/Hunselbeek",
                "unique_id": "vmm_L07_286",
            }
        ],
    )
    entry.add_to_hass(hass)
    return entry


def test_stations_are_those_with_a_recent_level() -> None:
    stations = {s["station"]: s for s in parse_stations(STATIONS, NOW)}
    assert set(stations) == {"L07_286", "K10_551"}
    hunselbeek = stations["L07_286"]
    assert (hunselbeek["name"], hunselbeek["river"]) == (
        "Sint-Katarina-Lombeek/Hunselbeek",
        "Hunselbeek",
    )
    assert hunselbeek["latitude"] == pytest.approx(50.8765)
    assert hunselbeek["series"] == SERIES
    assert stations["K10_551"]["series"] == {"0001": 1, "downstream_water_level": 2}
    assert parse_stations(None, NOW) == []
    assert parse_stations([], NOW) == []
    assert parse_stations(["junk"], NOW) == []


def test_a_station_name_without_a_water_has_no_river() -> None:
    rows = [HEADER, _row(("A", "Alone", "51.0", "4.0"), "9", "H", "H", "m")]
    assert parse_stations(rows, NOW)[0]["river"] == ""
    # With a spot between the place and the water, the water is last
    assert _row(("B", "Place/Spot/Beek", "51.0", "4.0"), "9", "H", "H", "m")
    rows = [HEADER, _row(("B", "Place/Spot/Beek", "51.0", "4.0"), "9", "H", "H", "m")]
    assert parse_stations(rows, NOW)[0]["river"] == "Beek"


def test_the_level_comes_from_the_best_series_the_station_has() -> None:
    plain = {("H", "H", "m"): 1, ("H", "Hopw", "m"): 2, ("H", "Hafw", "m"): 3}
    assert choose_series(plain) == {"0001": 1}
    upstream = {("H", "Hopw", "m"): 2, ("H", "Hafw", "m"): 3, ("v", "v", "m/s"): 4}
    assert choose_series(upstream) == {"0001": 2, "downstream_water_level": 3, "water_speed": 4}
    assert choose_series({("H", "Hafw", "m"): 3}) == {"0001": 3}
    assert choose_series({("Q", "Q", "m³/s"): 5}) == {"discharge": 5}
    # A unit we don't know is left out
    assert choose_series({("H", "H", "cm"): 1}) == {}


def test_values_are_in_utc_oldest_first_without_gaps() -> None:
    values = parse_values([*LEVELS, "junk", {"ts_id": "x"}, {"data": []}])
    levels = values[63071042]
    assert [r.value for r in levels] == [15.0, 15.1, 15.2, 15.3]
    assert levels[-1].time == datetime(2026, 10, 19, 18, 15, tzinfo=UTC)
    assert values[37855042] == []
    assert parse_values(None) == {}


def test_thresholds_in_use_are_kept_by_name() -> None:
    levels = parse_thresholds(THRESHOLD_LIST, THRESHOLD_VALUES, NOW)
    assert levels == {"prewaak": 17.2, "prealarm": 17.45, "alarm": 17.55}
    assert parse_thresholds(None, None, NOW) == {}


def test_thresholds_become_watch_alert_and_serious() -> None:
    assert alarm_thresholds({"prewaak": 1.0, "waak": 1.5, "prealarm": 2.0, "alarm": 3.0}) == {
        "watch": 1.0,
        "alert": 2.0,
        "serious": 3.0,
    }
    # The vigilance level stands in for a missing pre-vigilance one, and most stations
    # publish only some levels
    assert alarm_thresholds({"waak": 1.5, "alarm": 3.0}) == {
        "watch": 1.5,
        "alert": None,
        "serious": 3.0,
    }
    assert alarm_thresholds({}) is None


async def test_a_failed_request_is_a_waterlevel_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LIST_URL, status=500)
    with pytest.raises(WaterlevelError):
        await WaterinfoApi(async_get_clientsession(hass)).stations(NOW)


async def test_a_station_needs_a_recent_level(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(VALUES_URL, json=LEVELS)
    api = WaterinfoApi(async_get_clientsession(hass))
    assert await api.sensors(SERIES) == {"0001": 63071042, "discharge": 68262042}
    aioclient_mock.clear_requests()
    aioclient_mock.get(VALUES_URL, json=[LEVELS[1]])
    with pytest.raises(StationNotFound):
        await api.sensors(SERIES)


async def test_a_station_shows_its_readings_trend_thresholds_and_the_attribution(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(VALUES_URL, json=LEVELS)
    levels = {"prewaak": 15.2, "prealarm": 15.25, "alarm": 15.4}
    entry = _entry(hass, {"details": {"water_body": "Hunselbeek"}, "levels": levels})
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    level = hass.states.get("sensor.sint_katarina_lombeek_hunselbeek_water_level")
    assert level.state == "15.3"
    assert level.attributes["attribution"] == "Source: Waterinfo.be, Vlaamse overheid."
    assert hass.states.get("sensor.sint_katarina_lombeek_hunselbeek_discharge").state == "0.069"
    assert (
        float(hass.states.get("sensor.sint_katarina_lombeek_hunselbeek_water_level_trend").state)
        > 0
    )
    coordinator = station_coordinators(entry)[0][1]
    assert coordinator.default_thresholds() == (
        {"watch": 15.2, "alert": 15.25, "serious": 15.4},
        "alarm_levels",
    )
    assert coordinator.flood_stage() == "alert"
    info = hass.states.get("sensor.sint_katarina_lombeek_hunselbeek_station_information")
    assert info.state == "alarm_levels"
    assert info.attributes["pre_alarm_level_m"] == 15.25


async def test_a_station_without_thresholds_has_none(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(VALUES_URL, json=LEVELS)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = station_coordinators(entry)[0][1]
    assert coordinator.default_thresholds()[1] == "fallback"
    assert coordinator.flood_stage() is None


async def test_a_failed_request_keeps_the_last_reading(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(VALUES_URL, json=LEVELS)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    aioclient_mock.clear_requests()
    aioclient_mock.get(VALUES_URL, exc=aiohttp.ClientError("down"))
    frozen_now.tick(timedelta(minutes=15))
    await station_coordinators(entry)[0][1].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.sint_katarina_lombeek_hunselbeek_water_level").state == "15.3"


async def test_a_station_with_no_readings_retries_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(VALUES_URL, json=[])
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def _search(hass: HomeAssistant) -> Any:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "vmm"})
    assert result["description_placeholders"]["licence"] == (
        "Model licence for free reuse (Flanders) v1.0"
    )
    await hass.config_entries.flow.async_configure(result["flow_id"], {})
    area = {CONF_LOCATION: {"latitude": 50.9, "longitude": 4.2, CONF_RADIUS: 30000}}
    return await hass.config_entries.flow.async_configure(result["flow_id"], area)


async def test_a_station_is_added_from_a_search_with_its_thresholds(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(f"{LIST_URL}&ts_name=P.15", json=STATIONS)
    aioclient_mock.get(f"{LIST_URL}&station_no=L07_286", json=THRESHOLD_LIST)
    aioclient_mock.get(LAYER_URL, json=THRESHOLD_VALUES)
    aioclient_mock.get(VALUES_URL, json=LEVELS)
    result = await _search(hass)
    options = result["data_schema"].schema["stations"].config["options"]
    assert {o["value"] for o in options} == {"L07_286"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["L07_286"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = result["result"].subentries.values()
    assert subentry.unique_id == "vmm_L07_286"
    assert subentry.data[CONF_AVAILABLE_SENSORS] == ["0001", "discharge"]
    assert subentry.data[CONF_SERIES] == {"0001": 63071042, "discharge": 68262042}
    assert subentry.data[CONF_STATION_INFO]["details"] == {"water_body": "Hunselbeek"}
    assert subentry.data[CONF_STATION_INFO]["levels"] == {
        "prewaak": 17.2,
        "prealarm": 17.45,
        "alarm": 17.55,
    }


async def test_a_station_is_added_when_its_thresholds_cannot_be_read(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(f"{LIST_URL}&ts_name=P.15", json=STATIONS)
    aioclient_mock.get(f"{LIST_URL}&station_no=L07_286", status=500)
    aioclient_mock.get(VALUES_URL, json=LEVELS)
    result = await _search(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["L07_286"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = result["result"].subentries.values()
    assert "levels" not in subentry.data[CONF_STATION_INFO]


async def test_a_station_with_no_thresholds_is_still_added(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(f"{LIST_URL}&ts_name=P.15", json=STATIONS)
    aioclient_mock.get(f"{LIST_URL}&station_no=L07_286", json=[["ts_id", "ts_name"]])
    aioclient_mock.get(VALUES_URL, json=LEVELS)
    result = await _search(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["L07_286"]}
    )
    (subentry,) = result["result"].subentries.values()
    assert "levels" not in subentry.data[CONF_STATION_INFO]


async def test_a_station_with_no_recent_reading_cannot_be_added(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(f"{LIST_URL}&ts_name=P.15", json=STATIONS)
    result = await _search(hass)
    aioclient_mock.get(VALUES_URL, json=[])
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["L07_286"]}
    )
    assert result["errors"] == {"base": "station_no_data"}
