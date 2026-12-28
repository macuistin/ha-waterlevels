"""Tests for Finland, read from the Finnish Environment Institute's hydrology data."""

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
    SUBENTRY_STATION,
    SYKE_URL,
)
from custom_components.water_levels.country import station_coordinators
from custom_components.water_levels.syke_api import (
    DISCHARGE_QUANTITY,
    LEVEL_QUANTITY,
    SykeApi,
    parse_readings,
    parse_stations,
)

pytestmark = pytest.mark.usefixtures("real_countries")

PLACES = [
    {
        "Paikka_Id": 1862,
        "Suure_Id": 1,
        "Nimi": "Unnukka, Taipale, ylä",
        "KoordLat": "621815",
        "KoordLong": "275456",
        "PaaVesalNimi": "Vuoksi",
        "KuntaNimi": "Kuopio",
    },
    {
        "Paikka_Id": 1005,
        "Suure_Id": 2,
        "Nimi": "Niinivesi, Nokisenkoski",
        "KoordLat": "624241",
        "KoordLong": "265259",
        "PaaVesalNimi": "Kymijoki",
        "KuntaNimi": "",
    },
    {"Paikka_Id": 7, "Suure_Id": 9, "Nimi": "Ice", "KoordLat": "620000", "KoordLong": "270000"},
    {"Paikka_Id": 8, "Suure_Id": 1, "Nimi": "Nowhere", "KoordLat": None, "KoordLong": "270000"},
    {"Paikka_Id": 9, "Suure_Id": 1, "Nimi": "Odd", "KoordLat": "629999", "KoordLong": "270000"},
    {"Paikka_Id": "x", "Suure_Id": 1, "Nimi": "Bad id", "KoordLat": "620000", "KoordLong": "27"},
    "junk",
]
LEVELS = {
    "value": [
        {"Paikka_Id": 1862, "Aika": "2026-12-16T00:00:00", "Arvo": 120, "Lippu_id": None},
        {"Paikka_Id": 1862, "Aika": "2026-12-17T00:00:00", "Arvo": 999, "Lippu_id": 4},
        {"Paikka_Id": 1862, "Aika": "2026-12-18T00:00:00", "Arvo": 121, "Lippu_id": 108},
        {"Paikka_Id": 1862, "Aika": "bad", "Arvo": 5},
        {"Paikka_Id": 1862, "Aika": "2026-12-15T00:00:00", "Arvo": None},
        {"Paikka_Id": 1862, "Aika": "2026-12-14T00:00:00", "Arvo": True},
        {"Paikka_Id": 1862, "Aika": "2026-12-13T00:00:00", "Arvo": "text"},
        "junk",
    ]
}
FLOWS = {"value": [{"Paikka_Id": 1005, "Aika": "2026-12-18T00:00:00", "Arvo": "47.00"}]}
LEVEL_URL = f"{SYKE_URL}/Vedenkorkeus"
FLOW_URL = f"{SYKE_URL}/Virtaama"
PLACE_URL = f"{SYKE_URL}/Paikka"


def _entry(hass: HomeAssistant, place: str = "1862", sensors: list[str] | None = None) -> Any:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Finland",
        unique_id="country_fi",
        data={CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY, CONF_SOURCE: "fi"},
        subentries_data=[
            {
                "data": {
                    CONF_STATION: place,
                    CONF_STATION_NAME: "Unnukka, Taipale, ylä",
                    CONF_AVAILABLE_SENSORS: sensors or ["0001"],
                    "latitude": 62.3,
                    "longitude": 27.9,
                },
                "subentry_type": SUBENTRY_STATION,
                "title": "Unnukka",
                "unique_id": f"fi_{place}",
            }
        ],
    )
    entry.add_to_hass(hass)
    return entry


# --- Parsing ------------------------------------------------------------------------------


def test_places_become_stations_with_positions_in_degrees() -> None:
    stations = {s["station"]: s for s in parse_stations(PLACES)}
    # Ice thickness, no position, an impossible position and a bad id are left out
    assert set(stations) == {"1862", "1005"}
    level = stations["1862"]
    assert level["name"] == "Unnukka, Taipale, ylä"
    assert level["latitude"] == pytest.approx(62.304167)
    assert level["longitude"] == pytest.approx(27.915556)
    assert level["river"] == "Vuoksi"
    assert stations["1005"]["name"] == "Niinivesi, Nokisenkoski (discharge)"
    assert parse_stations(None) == []


def test_levels_are_in_metres_and_flagged_values_are_skipped() -> None:
    readings = parse_readings(LEVELS, LEVEL_QUANTITY)
    assert [r.value for r in readings] == [1.2, 1.21]
    assert readings[-1].time == datetime(2026, 12, 18, tzinfo=UTC)
    assert [r.value for r in parse_readings(FLOWS, DISCHARGE_QUANTITY)] == [47.0]
    assert parse_readings(None, LEVEL_QUANTITY) == []


# --- The client ---------------------------------------------------------------------------


async def test_every_page_of_places_is_read(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    second = f"{PLACE_URL}?page=2"
    # The more specific address first, as the mock answers with the first that matches
    aioclient_mock.get(second, json={"value": PLACES[1:]})
    aioclient_mock.get(PLACE_URL, json={"value": PLACES[:1], "odata.nextLink": second})
    stations = await SykeApi(async_get_clientsession(hass)).stations()
    assert {s["station"] for s in stations} == {"1862", "1005"}


async def test_a_bad_answer_is_a_waterlevel_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    api = SykeApi(async_get_clientsession(hass))
    aioclient_mock.get(PLACE_URL, json=["not", "an", "object"])
    with pytest.raises(WaterlevelError):
        await api.stations()
    aioclient_mock.clear_requests()
    aioclient_mock.get(PLACE_URL, status=500)
    with pytest.raises(WaterlevelError):
        await api.stations()


async def test_a_station_needs_a_value_in_the_last_two_weeks(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LEVEL_URL, json=LEVELS)
    api = SykeApi(async_get_clientsession(hass))
    await api.check("1862", LEVEL_QUANTITY, datetime(2026, 12, 18, 19, 0, tzinfo=UTC))
    with pytest.raises(StationNotFound):
        await api.check("1862", LEVEL_QUANTITY, datetime(2027, 2, 1, tzinfo=UTC))
    aioclient_mock.clear_requests()
    aioclient_mock.get(LEVEL_URL, json={"value": []})
    with pytest.raises(StationNotFound):
        await api.check("1862", LEVEL_QUANTITY, datetime(2026, 12, 18, tzinfo=UTC))


# --- A Finnish station --------------------------------------------------------------------


async def test_a_level_station_shows_the_daily_value_and_is_not_stale(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(LEVEL_URL, json=LEVELS)
    # The newest value is dated midnight, and it is now the evening after
    frozen_now.move_to("2026-12-18T20:00:00Z")
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    level = hass.states.get("sensor.unnukka_taipale_yla_water_level")
    assert level.state == "1.21"
    assert level.attributes["stale"] is False
    assert hass.states.get("sensor.unnukka_taipale_yla_flood_stage").state == "unknown"
    coordinator = station_coordinators(entry)[0][1]
    assert coordinator.stale_after == timedelta(hours=48)
    assert coordinator.update_interval == timedelta(minutes=180)


async def test_a_value_two_days_old_is_stale(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(LEVEL_URL, json=LEVELS)
    frozen_now.move_to("2026-12-20T20:00:00Z")
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    level = hass.states.get("sensor.unnukka_taipale_yla_water_level")
    assert level.attributes["stale"] is True


async def test_a_discharge_station_shows_its_flow(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(FLOW_URL, json=FLOWS)
    entry = _entry(hass, place="1005", sensors=["discharge"])
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert station_coordinators(entry)[0][1].data["discharge"] == 47.0


async def test_a_failed_request_keeps_the_last_reading(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(LEVEL_URL, json=LEVELS)
    frozen_now.move_to("2026-12-18T20:00:00Z")
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    aioclient_mock.clear_requests()
    aioclient_mock.get(LEVEL_URL, exc=aiohttp.ClientError("down"))
    frozen_now.tick(timedelta(hours=3))
    await station_coordinators(entry)[0][1].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.unnukka_taipale_yla_water_level").state == "1.21"


async def test_a_station_that_cannot_be_read_retries_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LEVEL_URL, status=500)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_a_source_that_updates_once_a_day_keeps_its_own_pace(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LEVEL_URL, json=LEVELS)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    hass.config_entries.async_update_entry(entry, options={"scan_interval": 15, "stale_hours": 3})
    await hass.async_block_till_done()
    coordinator = station_coordinators(entry)[0][1]
    assert coordinator.stale_after == timedelta(hours=48)
    assert coordinator.update_interval == timedelta(minutes=180)


# --- Adding a Finnish station -------------------------------------------------------------


async def _search(hass: HomeAssistant) -> Any:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "fi"})
    assert result["description_placeholders"]["licence"] == "CC BY 4.0"
    await hass.config_entries.flow.async_configure(result["flow_id"], {})
    area = {CONF_LOCATION: {"latitude": 62.3, "longitude": 27.9, CONF_RADIUS: 50000}}
    return await hass.config_entries.flow.async_configure(result["flow_id"], area)


async def test_a_station_is_added_from_a_search(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(PLACE_URL, json={"value": PLACES})
    aioclient_mock.get(LEVEL_URL, json=LEVELS)
    aioclient_mock.get(FLOW_URL, json=FLOWS)
    result = await _search(hass)
    options = result["data_schema"].schema["stations"].config["options"]
    assert next(o["value"] for o in options) == "1862"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["1862"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = result["result"].subentries.values()
    assert subentry.unique_id == "fi_1862"
    assert subentry.data[CONF_AVAILABLE_SENSORS] == ["0001"]
    assert subentry.data["station_info"]["details"] == {"river": "Vuoksi", "municipality": "Kuopio"}


async def test_a_discharge_station_is_added_with_a_discharge_sensor(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(PLACE_URL, json={"value": PLACES})
    aioclient_mock.get(FLOW_URL, json=FLOWS)
    area = {CONF_LOCATION: {"latitude": 62.7, "longitude": 26.9, CONF_RADIUS: 30000}}
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "fi"})
    await hass.config_entries.flow.async_configure(result["flow_id"], {})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], area)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["1005"]}
    )
    (subentry,) = result["result"].subentries.values()
    assert subentry.data[CONF_AVAILABLE_SENSORS] == ["discharge"]


async def test_a_station_with_no_recent_value_cannot_be_added(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(PLACE_URL, json={"value": PLACES})
    result = await _search(hass)
    aioclient_mock.get(LEVEL_URL, json={"value": []})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["1862"]}
    )
    assert result["errors"] == {"base": "station_no_data"}
