"""Tests for Wallonia, read from the SPW's hydrometry portal."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_LOCATION, CONF_RADIUS, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.water_levels.const import (
    CONF_AVAILABLE_SENSORS,
    CONF_ENTRY_KIND,
    CONF_SENSORS_VERSION,
    CONF_SERIES,
    CONF_SOURCE,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    DOMAIN,
    ENTRY_KIND_COUNTRY,
    SPW_URL,
    SUBENTRY_STATION,
)
from custom_components.water_levels.countries.wallonia.api import parse_stations, parse_thresholds
from custom_components.water_levels.countries.wallonia.coordinator import alarm_thresholds
from custom_components.water_levels.country import station_coordinators, station_subentries

pytestmark = pytest.mark.usefixtures("real_countries")

NOW = datetime(2026, 10, 19, 18, 30, tzinfo=UTC)
LIST_URL = f"{SPW_URL}?request=getTimeseriesList"
VALUES_URL = f"{SPW_URL}?request=getTimeseriesValues"
LAYER_URL = f"{SPW_URL}?request=getTimeseriesValueLayer"
HEADER = [
    "station_no",
    "station_name",
    "ts_id",
    "ts_name",
    "station_latitude",
    "station_longitude",
    "from",
    "to",
]
NAMES = (
    "02b-Hauteur.10min.Production,02b-Debit.10min,"
    "02b-Temperature.10min.Production,02b-Temperature.5min.Production,"
    "02a-Batterie.10min.Original"
)
RECENT = "2026-10-19T20:10:00.000+02:00"
OLD = "2026-08-01T10:00:00.000+02:00"


def _row(station: str, name: str, ts_id: str, ts_name: str, lat: str = "50.7", to: str = RECENT):
    return [station, name, ts_id, ts_name, lat, "4.36", "2014-04-24T17:20:00.000+02:00", to]


STATIONS = [
    HEADER,
    _row("L7840", " Braine l'Alleud ", "1", "02b-Hauteur.10min.Production"),
    _row("L7840", "Braine l'Alleud", "2", "02b-Debit.10min"),
    _row("L7840", "Braine l'Alleud", "9", "02b-Temperature.10min.Production"),
    _row("L7840", "Braine l'Alleud", "10", "02a-Batterie.10min.Original"),
    # No recent level, no position, and rows that aren't stations or series we read
    _row("OLD", "Old gauge", "3", "02b-Hauteur.10min.Production", to=OLD),
    _row("NOPOS", "No position", "4", "02b-Hauteur.10min.Production", lat=""),
    _row("NOID", "No id", "x", "02b-Hauteur.10min.Production"),
    _row("NODATE", "No date", "5", "02b-Hauteur.10min.Production", to=""),
    _row("OTHER", "Water temperature only", "6", "02b-Temperature.5min.Production"),
    _row("", "No station", "7", "02b-Hauteur.10min.Production"),
    _row("FLOW", "Flow only", "8", "02b-Debit.10min"),
    "junk",
]
THRESHOLD_LIST = [
    ["ts_id", "ts_name"],
    ["11", "9994-Hauteur.Alarme.Seuil1"],
    ["12", "9995-Hauteur.Alarme.Seuil2"],
    ["13", "9996-Hauteur.Alarme.Seuil3"],
    ["14", "9997-Hauteur.Alarme.Seuil4"],
    ["15", "Other"],
]
# Fixed levels, so each carries the placeholder time, and the fourth is unset
THRESHOLD_VALUES = [
    {"ts_id": 11, "ts_value": 1.9},
    {"ts_id": 12, "ts_value": 2.2},
    {"ts_id": 13, "ts_value": 2.4},
    {"ts_id": 14, "ts_value": None},
    {"ts_id": 15, "ts_value": 9.0},
    {"ts_id": "x"},
    "junk",
]
LEVELS = [
    {
        "ts_id": "1",
        "data": [
            ["2026-10-19T19:50:00.000+02:00", 0.25],
            ["2026-10-19T20:00:00.000+02:00", 0.3],
            ["2026-10-19T20:10:00.000+02:00", 0.4],
        ],
    },
    {"ts_id": "2", "data": [["2026-10-19T20:10:00.000+02:00", 0.12]]},
    {"ts_id": "9", "data": [["2026-10-19T20:10:00.000+02:00", 11.4]]},
    {"ts_id": "10", "data": [["2026-10-19T20:10:00.000+02:00", 12.6]]},
]
SERIES = {"0001": 1, "discharge": 2, "water_temperature": 9, "0003": 10}


def _entry(hass: HomeAssistant, info: dict[str, Any] | None = None) -> Any:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Wallonia",
        unique_id="country_spw",
        data={CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY, CONF_SOURCE: "spw"},
        subentries_data=[
            {
                "data": {
                    CONF_STATION: "L7840",
                    CONF_STATION_NAME: "Braine l'Alleud",
                    CONF_AVAILABLE_SENSORS: list(SERIES),
                    CONF_SENSORS_VERSION: 2,
                    CONF_SERIES: SERIES,
                    CONF_STATION_INFO: info or {},
                    "latitude": 50.7,
                    "longitude": 4.36,
                },
                "subentry_type": SUBENTRY_STATION,
                "title": "Braine l'Alleud",
                "unique_id": "spw_L7840",
            }
        ],
    )
    entry.add_to_hass(hass)
    return entry


def test_stations_are_those_with_a_recent_level() -> None:
    (station,) = parse_stations(STATIONS, NOW)
    assert (station["station"], station["name"]) == ("L7840", "Braine l'Alleud")
    assert station["series"] == SERIES
    assert station["latitude"] == pytest.approx(50.7)
    assert parse_stations(None, NOW) == []


def test_thresholds_are_kept_by_name() -> None:
    assert parse_thresholds(THRESHOLD_LIST, THRESHOLD_VALUES) == {
        "seuil1": 1.9,
        "seuil2": 2.2,
        "seuil3": 2.4,
    }
    assert parse_thresholds(None, None) == {}


def test_the_first_three_thresholds_become_watch_alert_and_serious() -> None:
    assert alarm_thresholds({"seuil1": 1.0, "seuil2": 2.0, "seuil3": 3.0, "seuil4": 4.0}) == {
        "watch": 1.0,
        "alert": 2.0,
        "serious": 3.0,
    }
    assert alarm_thresholds({"seuil2": 2.0}) == {"watch": None, "alert": 2.0, "serious": None}
    assert alarm_thresholds({}) is None


async def test_a_station_shows_its_readings_thresholds_and_the_attribution(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(VALUES_URL, json=LEVELS)
    entry = _entry(hass, {"levels": {"seuil1": 0.3, "seuil2": 0.35, "seuil3": 0.5, "seuil4": 0.6}})
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    level = hass.states.get("sensor.braine_l_alleud_water_level")
    assert level.state == "0.4"
    assert "Service public de Wallonie" in level.attributes["attribution"]
    assert hass.states.get("sensor.braine_l_alleud_discharge").state == "0.12"
    assert hass.states.get("sensor.braine_l_alleud_water_temperature").state == "11.4"
    battery = er.async_get(hass).async_get("sensor.braine_l_alleud_battery_voltage")
    assert battery is not None
    assert battery.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert battery.entity_category is EntityCategory.DIAGNOSTIC
    coordinator = station_coordinators(entry)[0][1]
    assert coordinator.default_thresholds() == (
        {"watch": 0.3, "alert": 0.35, "serious": 0.5},
        "alarm_levels",
    )
    assert coordinator.flood_stage() == "alert"
    info = hass.states.get("sensor.braine_l_alleud_station_information")
    assert info.attributes["alarm_threshold_4_level_m"] == 0.6


async def _search(hass: HomeAssistant) -> Any:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "spw"})
    assert result["description_placeholders"]["licence"] == "SPW terms of use"
    await hass.config_entries.flow.async_configure(result["flow_id"], {})
    area = {CONF_LOCATION: {"latitude": 50.7, "longitude": 4.4, CONF_RADIUS: 30000}}
    return await hass.config_entries.flow.async_configure(result["flow_id"], area)


async def test_a_station_is_added_from_a_search_with_its_thresholds(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(f"{LIST_URL}&ts_name={NAMES}", json=STATIONS)
    aioclient_mock.get(f"{LIST_URL}&station_no=L7840", json=THRESHOLD_LIST)
    aioclient_mock.get(LAYER_URL, json=THRESHOLD_VALUES)
    aioclient_mock.get(VALUES_URL, json=LEVELS)
    result = await _search(hass)
    options = result["data_schema"].schema["stations"].config["options"]
    assert [o["value"] for o in options] == ["L7840"]

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["L7840"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = result["result"].subentries.values()
    assert subentry.unique_id == "spw_L7840"
    assert subentry.data[CONF_SERIES] == SERIES
    assert subentry.data[CONF_STATION_INFO]["levels"] == {
        "seuil1": 1.9,
        "seuil2": 2.2,
        "seuil3": 2.4,
    }


async def test_a_station_is_added_when_its_thresholds_cannot_be_read(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(f"{LIST_URL}&ts_name={NAMES}", json=STATIONS)
    aioclient_mock.get(f"{LIST_URL}&station_no=L7840", status=500)
    aioclient_mock.get(VALUES_URL, json=LEVELS)
    result = await _search(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["L7840"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = result["result"].subentries.values()
    assert "levels" not in subentry.data[CONF_STATION_INFO]


async def test_a_station_with_no_thresholds_is_still_added(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(f"{LIST_URL}&ts_name={NAMES}", json=STATIONS)
    aioclient_mock.get(f"{LIST_URL}&station_no=L7840", json=[["ts_id", "ts_name"]])
    aioclient_mock.get(VALUES_URL, json=LEVELS)
    result = await _search(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["L7840"]}
    )
    (subentry,) = result["result"].subentries.values()
    assert "levels" not in subentry.data[CONF_STATION_INFO]


async def test_a_battery_alone_does_not_say_the_station_is_reporting(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(VALUES_URL, json=[LEVELS[-1]])
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_a_gauge_added_before_the_new_sensors_gets_them_at_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(f"{LIST_URL}&ts_name={NAMES}", json=STATIONS)
    aioclient_mock.get(f"{LIST_URL}&station_no=L7840", json=THRESHOLD_LIST)
    aioclient_mock.get(LAYER_URL, json=THRESHOLD_VALUES)
    aioclient_mock.get(VALUES_URL, json=LEVELS)
    entry = _entry(hass)
    (subentry,) = station_subentries(entry)
    old = {"0001": 1, "discharge": 2}
    hass.config_entries.async_update_subentry(
        entry,
        subentry,
        data={
            **subentry.data,
            CONF_AVAILABLE_SENSORS: list(old),
            CONF_SERIES: old,
            CONF_SENSORS_VERSION: 1,
        },
    )
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert subentry.data[CONF_SERIES] == SERIES
    assert hass.states.get("sensor.braine_l_alleud_water_temperature").state == "11.4"
    assert er.async_get(hass).async_get("sensor.braine_l_alleud_battery_voltage") is not None
