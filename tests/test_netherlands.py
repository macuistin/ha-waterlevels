"""Tests for the Netherlands, read from Rijkswaterstaat's WaterWebservices."""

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
    RWS_URL,
    SUBENTRY_STATION,
)
from custom_components.water_levels.countries.netherlands.api import (
    RwsApi,
    parse_catalogue,
    parse_latest,
)
from custom_components.water_levels.country import station_coordinators

pytestmark = pytest.mark.usefixtures("real_countries")

CATALOGUE_URL = f"{RWS_URL}/METADATASERVICES/OphalenCatalogus"
LATEST_URL = f"{RWS_URL}/ONLINEWAARNEMINGENSERVICES/OphalenLaatsteWaarnemingen"


def _meta(message_id: int, quantity: str, compartment: str = "OW") -> dict[str, Any]:
    return {
        "AquoMetadata_MessageID": message_id,
        "Compartiment": {"Code": compartment},
        "Grootheid": {"Code": quantity},
    }


def _place(message_id: int, code: str, name: str, lat: Any = 51.9, lon: Any = 4.1) -> Any:
    return {"Locatie_MessageID": message_id, "Code": code, "Naam": name, "Lat": lat, "Lon": lon}


CATALOGUE = {
    "Succesvol": True,
    "AquoMetadataLijst": [
        _meta(1, "WATHTE"),
        _meta(2, "Q"),
        _meta(3, "T"),
        _meta(4, "WATHTE", "LT"),
        _meta(5, "50%_L"),
    ],
    "LocatieLijst": [
        _place(10, "hoekvanholland", "Hoek van Holland"),
        _place(11, "lobith", "Lobith", 51.86, 6.11),
        _place(12, "onlytemp", "Only temperature"),
        _place(13, "air", "Air height"),
        _place(14, "nowhere", "Nowhere", None, None),
        _place(15, "", "No code"),
        "junk",
    ],
    "AquoMetadataLocatieLijst": [
        {"AquoMetaData_MessageID": 1, "Locatie_MessageID": 10},
        {"AquoMetaData_MessageID": 3, "Locatie_MessageID": 10},
        {"AquoMetaData_MessageID": 2, "Locatie_MessageID": 11},
        {"AquoMetaData_MessageID": 3, "Locatie_MessageID": 12},
        {"AquoMetaData_MessageID": 4, "Locatie_MessageID": 13},
        {"AquoMetaData_MessageID": 5, "Locatie_MessageID": 10},
        {"AquoMetaData_MessageID": 1, "Locatie_MessageID": 14},
        {"AquoMetaData_MessageID": 1, "Locatie_MessageID": 15},
        {"AquoMetaData_MessageID": 99, "Locatie_MessageID": 10},
        "junk",
    ],
}


def _series(
    quantity: str,
    unit: str,
    value: Any,
    time: str,
    datum: str = "NVT",
) -> dict[str, Any]:
    return {
        "AquoMetadata": {
            "Grootheid": {"Code": quantity},
            "Eenheid": {"Code": unit},
            "Hoedanigheid": {"Code": datum},
        },
        "MetingenLijst": [{"Meetwaarde": {"Waarde_Numeriek": value}, "Tijdstip": time}],
    }


LATEST = {
    "Succesvol": True,
    "WaarnemingenLijst": [
        # A retired series from decades ago, and a newer one on NAP
        _series("WATHTE", "cm", -36.0, "1960-12-31T23:40:00.000+01:00", "NAP"),
        _series("WATHTE", "cm", 59.0, "2026-10-19T20:10:00.000+02:00", "NAP"),
        _series("WATHTE", "cm", 61.0, "2026-10-19T20:10:00.000+02:00", "MSL"),
        _series("WATHTE", "m", 9.0, "2026-10-19T20:20:00.000+02:00"),
        _series("WATHTE", "cm", 999999999.0, "2026-10-19T20:20:00.000+02:00"),
        _series("Q", "m3/s", 142.5, "2026-10-19T20:10:00.000+02:00"),
        _series("Q", "m3/d", 5.0, "2026-10-19T20:20:00.000+02:00"),
        _series("T", "oC", 8.4, "2026-10-19T20:10:00.000+02:00"),
        _series("T", "oC", True, "2026-10-19T20:10:00.000+02:00"),
        _series("T", "oC", 7.0, "bad time"),
        {"AquoMetadata": {"Grootheid": {"Code": "T"}}, "MetingenLijst": []},
        {"AquoMetadata": "junk"},
        "junk",
    ],
}
OLD = {"Succesvol": True, "WaarnemingenLijst": [LATEST["WaarnemingenLijst"][0]]}


def _entry(hass: HomeAssistant, sensors: list[str] | None = None) -> Any:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Netherlands",
        unique_id="country_nl",
        data={CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY, CONF_SOURCE: "nl"},
        subentries_data=[
            {
                "data": {
                    CONF_STATION: "hoekvanholland",
                    CONF_STATION_NAME: "Hoek van Holland",
                    CONF_AVAILABLE_SENSORS: sensors or ["0001", "discharge", "water_temperature"],
                    "latitude": 51.98,
                    "longitude": 4.12,
                },
                "subentry_type": SUBENTRY_STATION,
                "title": "Hoek van Holland",
                "unique_id": "nl_hoekvanholland",
            }
        ],
    )
    entry.add_to_hass(hass)
    return entry


# --- Parsing ------------------------------------------------------------------------------


def test_the_catalogue_lists_locations_with_a_height_or_a_discharge() -> None:
    stations = {s["station"]: s for s in parse_catalogue(CATALOGUE)}
    # Only a temperature, only the air, no position and no code are left out
    assert set(stations) == {"hoekvanholland", "lobith"}
    assert stations["lobith"]["name"] == "Lobith"
    assert (stations["lobith"]["latitude"], stations["lobith"]["longitude"]) == (51.86, 6.11)
    assert parse_catalogue(None) == []


def test_the_newest_valid_series_of_each_quantity_wins() -> None:
    latest = parse_latest(LATEST)
    level = latest["level"]
    # The retired series, a unit we don't know and a missing value lose; NAP beats MSL at a tie
    assert level["reading"].value == 0.59
    assert level["datum"] == "NAP"
    assert level["reading"].time == datetime(2026, 10, 19, 18, 10, tzinfo=UTC)
    assert latest["discharge"]["reading"].value == 142.5
    assert latest["temperature"]["reading"].value == 8.4
    assert parse_latest(None) == {}


# --- The client ---------------------------------------------------------------------------


async def test_a_failed_request_is_a_waterlevel_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    api = RwsApi(async_get_clientsession(hass))
    aioclient_mock.post(CATALOGUE_URL, status=500)
    with pytest.raises(WaterlevelError):
        await api.stations()
    aioclient_mock.clear_requests()
    aioclient_mock.post(LATEST_URL, json={"Succesvol": False, "Foutmelding": "no"})
    with pytest.raises(WaterlevelError):
        await api.latest("hoekvanholland")


async def test_a_station_needs_a_recent_height_or_discharge(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    api = RwsApi(async_get_clientsession(hass))
    now = datetime(2026, 10, 19, 18, 30, tzinfo=UTC)
    aioclient_mock.post(LATEST_URL, json=LATEST)
    sensors, details = await api.sensors("hoekvanholland", now)
    assert sensors == ["0001", "discharge", "water_temperature"]
    assert details == {"datum": "NAP"}
    aioclient_mock.clear_requests()
    aioclient_mock.post(LATEST_URL, json=OLD)
    with pytest.raises(StationNotFound):
        await api.sensors("hoekvanholland", now)
    # A discharge-only location has no datum
    aioclient_mock.clear_requests()
    flow_only = {"WaarnemingenLijst": [LATEST["WaarnemingenLijst"][5]]}
    aioclient_mock.post(LATEST_URL, json=flow_only)
    assert await api.sensors("lobith", now) == (["discharge"], {})


# --- A Dutch station ----------------------------------------------------------------------


async def test_a_station_shows_its_readings_and_trend(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.post(LATEST_URL, json=LATEST)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("sensor.hoek_van_holland_water_level").state == "0.59"
    assert hass.states.get("sensor.hoek_van_holland_discharge").state == "142.5"
    assert hass.states.get("sensor.hoek_van_holland_water_temperature").state == "8.4"
    assert hass.states.get("sensor.hoek_van_holland_flood_stage").state == "unknown"


async def test_the_trend_comes_from_the_readings_seen_since_start(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.post(LATEST_URL, json=LATEST)
    entry = _entry(hass, sensors=["0001"])
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = station_coordinators(entry)[0][1]
    assert coordinator.data["trend_rate"] is None

    for clock, value in (("20:30", 63.0), ("20:50", 67.0), ("21:10", 71.0)):
        newer = _series("WATHTE", "cm", value, f"2026-10-19T{clock}:00.000+02:00", "NAP")
        aioclient_mock.clear_requests()
        aioclient_mock.post(LATEST_URL, json={"WaarnemingenLijst": [newer]})
        frozen_now.tick(timedelta(minutes=20))
        await coordinator.async_refresh()
    assert coordinator.data["trend_rate"] > 0


async def test_a_discharge_only_station_is_not_stale_or_unavailable(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    flow_only = {"WaarnemingenLijst": [LATEST["WaarnemingenLijst"][5]]}
    aioclient_mock.post(LATEST_URL, json=flow_only)
    entry = _entry(hass, sensors=["discharge"])
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("sensor.hoek_van_holland_discharge").state == "142.5"


async def test_a_failed_request_keeps_the_last_reading(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.post(LATEST_URL, json=LATEST)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    aioclient_mock.clear_requests()
    aioclient_mock.post(LATEST_URL, exc=aiohttp.ClientError("down"))
    frozen_now.tick(timedelta(minutes=15))
    await station_coordinators(entry)[0][1].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.hoek_van_holland_water_level").state == "0.59"


async def test_a_station_that_cannot_be_read_retries_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.post(LATEST_URL, status=500)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


# --- Adding a Dutch station ---------------------------------------------------------------


async def _search(hass: HomeAssistant) -> Any:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "nl"})
    assert result["description_placeholders"]["licence"] == "Public domain"
    await hass.config_entries.flow.async_configure(result["flow_id"], {})
    area = {CONF_LOCATION: {"latitude": 51.9, "longitude": 4.1, CONF_RADIUS: 30000}}
    return await hass.config_entries.flow.async_configure(result["flow_id"], area)


async def test_a_station_is_added_from_a_search(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.post(CATALOGUE_URL, json=CATALOGUE)
    aioclient_mock.post(LATEST_URL, json=LATEST)
    result = await _search(hass)
    options = result["data_schema"].schema["stations"].config["options"]
    assert [o["value"] for o in options] == ["hoekvanholland"]

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["hoekvanholland"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = result["result"].subentries.values()
    assert subentry.unique_id == "nl_hoekvanholland"
    assert subentry.data[CONF_AVAILABLE_SENSORS] == ["0001", "discharge", "water_temperature"]
    assert subentry.data["station_info"]["details"] == {"datum": "NAP"}


async def test_a_station_with_no_recent_reading_cannot_be_added(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.post(CATALOGUE_URL, json=CATALOGUE)
    result = await _search(hass)
    aioclient_mock.post(LATEST_URL, json=OLD)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["hoekvanholland"]}
    )
    assert result["errors"] == {"base": "station_no_data"}
