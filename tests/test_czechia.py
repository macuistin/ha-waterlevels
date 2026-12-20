"""Tests for Czechia, read from the Czech Hydrometeorological Institute's open data."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import aiohttp
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_LOCATION, CONF_RADIUS
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.water_levels.api import Reading, StationNotFound, WaterlevelError
from custom_components.water_levels.const import (
    CHMI_URL,
    CONF_AVAILABLE_SENSORS,
    CONF_ENTRY_KIND,
    CONF_OBJECT_ID,
    CONF_SOURCE,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    DOMAIN,
    ENTRY_KIND_COUNTRY,
    SUBENTRY_STATION,
)
from custom_components.water_levels.countries.czechia.api import ChmiApi, parse_data, parse_stations
from custom_components.water_levels.countries.czechia.coordinator import CzechiaCoordinator
from custom_components.water_levels.country import station_coordinators

pytestmark = pytest.mark.usefixtures("real_countries")

META_URL = f"{CHMI_URL}/metadata/meta1.json"
HEADER = (
    "objID,DBC,STATION_NAME,STREAM_NAME,GEOGR1,GEOGR2,SPA_TYP,SPAH_DS,SPAH_UNIT,DRYH,"
    "SPA1H,SPA2H,SPA3H,SPA4H,SPAQ_DS,SPAQ_UNIT,DRYQ,SPA1Q,SPA2Q,SPA3Q,SPA4Q,ISFORECAST"
)
SPINDLER = "001000"
PROSECNE = "003000"


def _row(station: str, name: str, river: str, lat: float, lon: float, *degrees: Any) -> list[Any]:
    """A metadata row: the station, then its degrees 1 to 3 and the rest as CHMI has them."""
    return [
        f"0-203-1-{station}", station, name, river, lat, lon,
        "H", "vodní stav", "CM", 87, *degrees, 297, "průtok", "M3_S", 0.4, 19, 39, 54, 137, 0,
    ]  # fmt: skip


META = {
    "data": {
        "type": "DataCollection",
        "data": {
            "header": HEADER,
            "values": [
                _row(SPINDLER, "Špindlerův Mlýn", "Labe", 50.7231692, 15.5980379, 165, 200, 220),
                # Degrees missing: no thresholds
                _row(PROSECNE, "Prosečné", "Malé Labe", 50.552152, 15.694443, None, None, None),
                # No position, and a short row
                ["0-203-1-009", "009", "Lost", "x", None, None] + [None] * 16,
                ["short"],
                "junk",
            ],
        },
    }
}


def _series(kind: str, unit: str, values: list[tuple[str, Any]]) -> dict[str, Any]:
    return {"tsConID": kind, "unit": unit, "tsData": [{"dt": dt, "value": v} for dt, v in values]}


# Levels are in centimetres and rising; the file also has a forecast and a temperature
DATA = {
    "objList": [
        {
            "objID": f"0-203-1-{SPINDLER}",
            "tsList": [
                _series(
                    "H",
                    "CM",
                    [
                        ("2026-10-19T17:00:00Z", 90),
                        ("2026-10-19T17:30:00Z", 94),
                        ("2026-10-19T18:00:00Z", 98),
                        ("2026-10-19T18:10:00Z", 100),
                        ("2026-10-19T18:20:00Z", None),
                    ],
                ),
                _series("H_F", "CM", [("2026-10-22T00:00:00Z", 150)]),
                _series("Q", "M3_S", [("2026-10-19T18:10:00Z", 3.5)]),
                _series("TH", "0C", [("2026-10-19T18:10:00Z", 4.1)]),
                _series("Q", "L_S", [("2026-10-19T18:10:00Z", 5)]),
                "junk",
            ],
        }
    ]
}


def _entry(hass: HomeAssistant, levels: dict[str, float] | None = None) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Czechia",
        unique_id="country_cz",
        data={CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY, CONF_SOURCE: "cz"},
        subentries_data=[
            {
                "data": {
                    CONF_STATION: SPINDLER,
                    CONF_OBJECT_ID: f"0-203-1-{SPINDLER}",
                    CONF_STATION_NAME: "Špindlerův Mlýn",
                    CONF_AVAILABLE_SENSORS: ["0001", "discharge", "water_temperature"],
                    "latitude": 50.72,
                    "longitude": 15.6,
                    CONF_STATION_INFO: {"details": {"river": "Labe"}, "levels": levels or {}},
                },
                "subentry_type": SUBENTRY_STATION,
                "title": "Špindlerův Mlýn, Labe",
                "unique_id": f"cz_{SPINDLER}",
            }
        ],
    )
    entry.add_to_hass(hass)
    return entry


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


# --- Parsing ------------------------------------------------------------------------------


def test_parse_stations_reads_the_flood_degrees_in_metres() -> None:
    stations = parse_stations(META)
    assert [s["station"] for s in stations] == [SPINDLER, PROSECNE]
    assert stations[0] == {
        "station": SPINDLER,
        "object_id": f"0-203-1-{SPINDLER}",
        "name": "Špindlerův Mlýn",
        "river": "Labe",
        "latitude": 50.7231692,
        "longitude": 15.5980379,
        "levels": {"spa1": 1.65, "spa2": 2.0, "spa3": 2.2},
    }
    assert stations[1]["levels"] == {}


@pytest.mark.parametrize(
    "payload",
    [
        None,
        {},
        {"data": {"data": {"header": 5, "values": []}}},
        {"data": {"data": {"header": "a,b", "values": []}}},
    ],
)
def test_parse_stations_of_nothing(payload: object) -> None:
    assert parse_stations(payload) == []


def test_parse_stations_without_the_degree_columns() -> None:
    header = "objID,DBC,STATION_NAME,STREAM_NAME,GEOGR1,GEOGR2"
    payload = {"data": {"data": {"header": header, "values": [["o", "1", "A", "", 50.0, 15.0]]}}}
    (station,) = parse_stations(payload)
    assert station["levels"] == {} and station["river"] == ""


def test_parse_data_converts_centimetres_and_skips_other_series() -> None:
    parsed = parse_data(DATA)
    assert [r.value for r in parsed["H"]] == [0.9, 0.94, 0.98, 1.0]
    assert parsed["H"][-1] == Reading(datetime(2026, 10, 19, 18, 10, tzinfo=UTC), 1.0)
    # The flow in litres a second and the forecast are left out
    assert parsed["Q"] == [Reading(datetime(2026, 10, 19, 18, 10, tzinfo=UTC), 3.5)]
    assert parsed["TH"] == [Reading(datetime(2026, 10, 19, 18, 10, tzinfo=UTC), 4.1)]
    assert set(parsed) == {"H", "Q", "TH"}


@pytest.mark.parametrize("payload", [None, {}, {"objList": []}, {"objList": [{"tsList": 1}]}])
def test_parse_data_of_nothing(payload: object) -> None:
    assert parse_data(payload) == {}


# --- The client ---------------------------------------------------------------------------


async def test_sensors_say_what_a_station_has(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(f"{CHMI_URL}/data/0-203-1-{SPINDLER}.json", json=DATA)
    api = ChmiApi(async_get_clientsession(hass))
    now = datetime(2026, 10, 19, 18, 30, tzinfo=UTC)
    assert await api.sensors(f"0-203-1-{SPINDLER}", now) == [
        "0001",
        "discharge",
        "water_temperature",
    ]
    with pytest.raises(StationNotFound):
        await api.sensors(f"0-203-1-{SPINDLER}", datetime(2026, 11, 30, tzinfo=UTC))


async def test_a_missing_file_is_station_not_found(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(f"{CHMI_URL}/data/x.json", status=404)
    with pytest.raises(StationNotFound):
        await ChmiApi(async_get_clientsession(hass)).readings("x")


# --- A Czech station ----------------------------------------------------------------------


async def test_a_station_shows_its_level_flow_trend_and_degrees(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(f"{CHMI_URL}/data/0-203-1-{SPINDLER}.json", json=DATA)
    entry = _entry(hass, {"spa1": 1.65, "spa2": 2.0, "spa3": 2.2})
    await _setup(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("sensor.spindleruv_mlyn_water_level").state == "1.0"
    assert hass.states.get("sensor.spindleruv_mlyn_discharge").state == "3.5"
    assert hass.states.get("sensor.spindleruv_mlyn_water_temperature").state == "4.1"
    info = hass.states.get("sensor.spindleruv_mlyn_station_information")
    assert info.state == "flood_degrees"
    assert info.attributes["river"] == "Labe"
    assert info.attributes["flood_degree_1_level_m"] == 1.65
    assert info.attributes["flood_degree_2_level_m"] == 2.0
    assert info.attributes["flood_degree_3_level_m"] == 2.2
    coordinator = station_coordinators(entry)[0][1]
    assert isinstance(coordinator, CzechiaCoordinator)
    assert coordinator.data["trend_rate"] > 0
    # CHMI's files are not read more often than every 30 minutes
    assert coordinator.update_interval == timedelta(minutes=30)
    assert CzechiaCoordinator.min_scan_interval == 30


async def test_a_station_has_no_flood_alert_stage_or_thresholds(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """ČHMÚ's terms bar warnings: the data stays available, the integration never alerts."""
    aioclient_mock.get(f"{CHMI_URL}/data/0-203-1-{SPINDLER}.json", json=DATA)
    entry = _entry(hass, {"spa1": 0.1, "spa2": 0.2, "spa3": 0.3})
    await _setup(hass, entry)

    # The level is above every degree, yet nothing alerts
    assert hass.states.get("sensor.spindleruv_mlyn_water_level").state == "1.0"
    coordinator = station_coordinators(entry)[0][1]
    assert coordinator.is_alert() is None
    assert coordinator.flood_stage() is None
    registry = er.async_get(hass)
    for platform, name in (
        ("binary_sensor", "flood_alert"),
        ("sensor", "flood_stage"),
        ("number", "watch_level"),
        ("number", "alert_level"),
        ("number", "serious_level"),
    ):
        assert not [
            e
            for e in registry.entities.values()
            if e.platform == "water_levels" and e.domain == platform and name in e.entity_id
        ], name
    # The freshness entities and the degrees stay for the user's own automations
    assert hass.states.get("binary_sensor.spindleruv_mlyn_data_stale") is not None


async def test_a_station_without_degrees_has_none_on_station_information(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(f"{CHMI_URL}/data/0-203-1-{SPINDLER}.json", json=DATA)
    await _setup(hass, _entry(hass))
    info = hass.states.get("sensor.spindleruv_mlyn_station_information")
    assert info.state == "flood_degrees"
    assert "flood_degree_1_level_m" not in info.attributes
    assert "default_watch_level_m" not in info.attributes


async def test_the_options_offer_no_alert_stage_for_czechia(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(f"{CHMI_URL}/data/0-203-1-{SPINDLER}.json", json=DATA)
    entry = _entry(hass)
    await _setup(hass, entry)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert "alert_stage" not in result["data_schema"].schema
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"scan_interval": 30, "stale_hours": 6}
    )
    assert result["type"] == "create_entry"
    assert "alert_stage" not in entry.options


async def test_a_failed_download_keeps_the_last_readings(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(f"{CHMI_URL}/data/0-203-1-{SPINDLER}.json", json=DATA)
    entry = _entry(hass)
    await _setup(hass, entry)

    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{CHMI_URL}/data/0-203-1-{SPINDLER}.json", exc=aiohttp.ClientError("down"))
    frozen_now.tick(timedelta(minutes=30))
    await station_coordinators(entry)[0][1].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.spindleruv_mlyn_water_level").state == "1.0"


async def test_a_station_never_read_retries_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(f"{CHMI_URL}/data/0-203-1-{SPINDLER}.json", status=500)
    entry = _entry(hass)
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY


# --- Adding a Czech station ---------------------------------------------------------------

AREA = {CONF_LOCATION: {"latitude": 50.72, "longitude": 15.6, CONF_RADIUS: 30000}}


async def test_a_station_is_added_from_a_search(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(META_URL, json=META)
    aioclient_mock.get(f"{CHMI_URL}/data/0-203-1-{SPINDLER}.json", json=DATA)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "cz"})
    placeholders = result["description_placeholders"]
    assert placeholders["publisher"] == "ČHMÚ"
    assert "may not be used to issue flood warnings" in placeholders["attribution"]
    await hass.config_entries.flow.async_configure(result["flow_id"], {})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], AREA)
    options = result["data_schema"].schema["stations"].config["options"]
    assert [o["value"] for o in options] == [SPINDLER, PROSECNE]
    assert options[0]["label"].startswith("Špindlerův Mlýn, Labe (001000), ")

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": [SPINDLER]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = result["result"].subentries.values()
    assert subentry.unique_id == f"cz_{SPINDLER}"
    assert subentry.data[CONF_OBJECT_ID] == f"0-203-1-{SPINDLER}"
    assert subentry.data[CONF_STATION_INFO]["levels"] == {"spa1": 1.65, "spa2": 2.0, "spa3": 2.2}


async def test_a_search_failure_is_reported(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(META_URL, status=500)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "cz"})
    await hass.config_entries.flow.async_configure(result["flow_id"], {})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], AREA)
    assert result["errors"] == {"base": "country_unreachable"}
    with pytest.raises(WaterlevelError):
        await ChmiApi(async_get_clientsession(hass)).stations()


async def test_a_station_with_only_a_temperature_is_not_found(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    data = {"objList": [{"tsList": [_series("TH", "0C", [("2026-10-19T18:10:00Z", 4.1)])]}]}
    aioclient_mock.get(f"{CHMI_URL}/data/only-temperature.json", json=data)
    api = ChmiApi(async_get_clientsession(hass))
    with pytest.raises(StationNotFound):
        await api.sensors("only-temperature", datetime(2026, 10, 19, 18, 30, tzinfo=UTC))
