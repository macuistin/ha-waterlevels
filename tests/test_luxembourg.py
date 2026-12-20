"""Tests for Luxembourg, read from the Administration de la gestion de l'eau's open data."""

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
    AGE_LEVELS_URL,
    AGE_STATIONS_URL,
    CONF_AGE_NAME,
    CONF_AVAILABLE_SENSORS,
    CONF_ENTRY_KIND,
    CONF_SOURCE,
    CONF_STATION,
    CONF_STATION_NAME,
    DOMAIN,
    ENTRY_KIND_COUNTRY,
    SUBENTRY_STATION,
)
from custom_components.water_levels.countries.luxembourg.api import (
    AgeApi,
    parse_levels,
    parse_locations,
    station_slug,
)
from custom_components.water_levels.country import station_coordinators

pytestmark = pytest.mark.usefixtures("real_countries")

# Luxembourg's summer time (UTC+2) is in force on the tests' date, 19 October 2026
HEADER = ",".join(
    ['"Name"', '"Number"', '"Unit"']
    + [f'"19.10.2026 {t}"' for t in ("19:15", "19:30", "19:45", "20:00", "20:15")]
)
LEVELS_CSV = "\n".join(
    [
        HEADER,
        '"Bissen","","cm","60.0","62.0","64.0","66.0","70.0"',
        '"Ettelbrück / Wark","","cm","","","","","312.5"',
        '"SN_Remich","","cm","350.0","346.0","","",""',
        '"Perl","","m","2.25","2.25","","",""',
        '"Silent","","cm","","","","",""',
        '"Odd","","feet","1","2","3","4","5"',
        '"","","cm","1","2","3","4","5"',
        "",
    ]
)
LOCATIONS = {
    "features": [
        {
            "properties": {"Nom": "Bissen", "Etat_de_se": "En service"},
            "geometry": {"coordinates": [6.07, 49.79]},
        },
        {
            "properties": {"Nom": "Ettelbrück / Wark", "Etat_de_se": "En service"},
            "geometry": {"coordinates": [6.09, 49.85]},
        },
        {
            "properties": {"Nom": "Remich", "Etat_de_se": "En service"},
            "geometry": {"coordinates": [6.37, 49.54]},
        },
        {
            "properties": {"Nom": "Closed", "Etat_de_se": "Hors service"},
            "geometry": {"coordinates": [6.0, 49.0]},
        },
        {"properties": {"Nom": "No position", "Etat_de_se": "En service"}, "geometry": None},
        {
            "properties": {"Nom": "Bad position", "Etat_de_se": "En service"},
            "geometry": {"coordinates": ["a", "b"]},
        },
        "junk",
    ]
}


def _entry(hass: HomeAssistant, name: str = "Bissen") -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Luxembourg",
        unique_id="country_lu",
        data={CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY, CONF_SOURCE: "lu"},
        subentries_data=[
            {
                "data": {
                    CONF_STATION: "bissen",
                    CONF_AGE_NAME: name,
                    CONF_STATION_NAME: "Bissen",
                    CONF_AVAILABLE_SENSORS: ["0001"],
                    "latitude": 49.79,
                    "longitude": 6.07,
                },
                "subentry_type": SUBENTRY_STATION,
                "title": "Bissen",
                "unique_id": "lu_bissen",
            }
        ],
    )
    entry.add_to_hass(hass)
    return entry


# --- Parsing ------------------------------------------------------------------------------


def test_levels_are_read_in_metres_and_in_utc() -> None:
    levels = parse_levels(LEVELS_CSV)
    assert [r.value for r in levels["Bissen"]] == [0.6, 0.62, 0.64, 0.66, 0.7]
    # 20:15 in summer time is 18:15 UTC
    assert levels["Bissen"][-1].time == datetime(2026, 10, 19, 18, 15, tzinfo=UTC)
    assert [r.value for r in levels["Perl"]] == [2.25, 2.25]
    assert len(levels["Ettelbrück / Wark"]) == 1
    # A station with no reading, an unknown unit or no name is left out
    assert set(levels) == {"Bissen", "Ettelbrück / Wark", "SN_Remich", "Perl"}


def test_the_hour_the_clocks_go_back_is_read_twice() -> None:
    header = '"Name","Number","Unit"' + "".join(
        f',"25.10.2026 {t}"' for t in ("01:45", "02:00", "02:30", "02:00", "02:30", "03:00")
    )
    levels = parse_levels(header + '\n"Bissen","","cm","1","2","3","4","5","6"')
    assert [r.time.strftime("%d %H:%M") for r in levels["Bissen"]] == [
        "24 23:45",  # 01:45 summer time
        "25 00:00",  # 02:00 summer time
        "25 00:30",
        "25 01:00",  # 02:00 winter time, the second time round
        "25 01:30",
        "25 02:00",  # 03:00 winter time
    ]


@pytest.mark.parametrize(
    "text", ["", '"Name","Number","Unit"', '"Name","Number","Unit","bad time"\n"A","","cm","1"']
)
def test_levels_of_nothing(text: str) -> None:
    assert parse_levels(text) == {}


def test_locations_skip_closed_and_unplaced_stations() -> None:
    assert parse_locations(LOCATIONS) == {
        "Bissen": (49.79, 6.07),
        "Ettelbrück / Wark": (49.85, 6.09),
        "Remich": (49.54, 6.37),
    }
    assert parse_locations(None) == {}


def test_station_keys_are_plain_letters() -> None:
    assert station_slug("Ettelbrück / Wark") == "ettelbruck_wark"
    assert station_slug("SN_Remich") == "sn_remich"
    assert station_slug("Esch-Sure") == "esch_sure"


# --- The client ---------------------------------------------------------------------------


async def test_stations_join_the_levels_to_the_positions(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(AGE_LEVELS_URL, text=LEVELS_CSV)
    aioclient_mock.get(AGE_STATIONS_URL, json=LOCATIONS)
    stations = await AgeApi(async_get_clientsession(hass)).stations()
    # Perl has no position, and Remich's levels file name differs from the station layer's
    assert {s["age_name"]: s["station"] for s in stations} == {
        "Bissen": "bissen",
        "Ettelbrück / Wark": "ettelbruck_wark",
        "SN_Remich": "sn_remich",
    }
    remich = next(s for s in stations if s["age_name"] == "SN_Remich")
    assert remich["name"] == "Remich"
    assert (remich["latitude"], remich["longitude"]) == (49.54, 6.37)


async def test_a_failed_download_is_a_waterlevel_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(AGE_LEVELS_URL, status=500)
    with pytest.raises(WaterlevelError):
        await AgeApi(async_get_clientsession(hass)).levels()


async def test_a_station_must_have_a_recent_reading(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(AGE_LEVELS_URL, text=LEVELS_CSV)
    api = AgeApi(async_get_clientsession(hass))
    await api.check("Bissen", datetime(2026, 10, 19, 18, 30, tzinfo=UTC))
    with pytest.raises(StationNotFound):
        await api.check("Bissen", datetime(2026, 11, 30, tzinfo=UTC))
    with pytest.raises(StationNotFound):
        await api.check("Nowhere", datetime(2026, 10, 19, 18, 30, tzinfo=UTC))


# --- A Luxembourg station -----------------------------------------------------------------


async def test_a_station_shows_its_level_and_trend(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(AGE_LEVELS_URL, text=LEVELS_CSV)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    level = hass.states.get("sensor.bissen_water_level")
    assert level.state == "0.7"
    assert level.attributes["last_reported"] == "2026-10-19T18:15:00+00:00"
    assert station_coordinators(entry)[0][1].data["trend_rate"] > 0
    # No thresholds are published with the levels
    assert hass.states.get("sensor.bissen_flood_stage").state == "unknown"


async def test_a_failed_download_keeps_the_last_reading(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(AGE_LEVELS_URL, text=LEVELS_CSV)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    aioclient_mock.clear_requests()
    aioclient_mock.get(AGE_LEVELS_URL, exc=aiohttp.ClientError("down"))
    frozen_now.tick(timedelta(minutes=15))
    await station_coordinators(entry)[0][1].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.bissen_water_level").state == "0.7"


async def test_a_station_missing_from_the_file_retries_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(AGE_LEVELS_URL, text=LEVELS_CSV)
    entry = _entry(hass, name="Gone")
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


# --- Adding a Luxembourg station ----------------------------------------------------------


async def test_a_station_is_added_from_a_search(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(AGE_LEVELS_URL, text=LEVELS_CSV)
    aioclient_mock.get(AGE_STATIONS_URL, json=LOCATIONS)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "lu"})
    assert result["description_placeholders"]["licence"] == "CC0"
    await hass.config_entries.flow.async_configure(result["flow_id"], {})
    area = {CONF_LOCATION: {"latitude": 49.8, "longitude": 6.1, CONF_RADIUS: 30000}}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], area)
    options = result["data_schema"].schema["stations"].config["options"]
    assert [o["value"] for o in options] == ["bissen", "ettelbruck_wark"]

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["ettelbruck_wark"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = result["result"].subentries.values()
    assert subentry.unique_id == "lu_ettelbruck_wark"
    assert subentry.data[CONF_AGE_NAME] == "Ettelbrück / Wark"
    assert subentry.data[CONF_AVAILABLE_SENSORS] == ["0001"]


async def test_a_station_with_no_recent_reading_cannot_be_added(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(AGE_LEVELS_URL, text=LEVELS_CSV)
    aioclient_mock.get(AGE_STATIONS_URL, json=LOCATIONS)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "lu"})
    await hass.config_entries.flow.async_configure(result["flow_id"], {})
    area = {CONF_LOCATION: {"latitude": 49.8, "longitude": 6.1, CONF_RADIUS: 30000}}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], area)
    # The file has moved on by the time the station is added: it is a month later
    aioclient_mock.clear_requests()
    aioclient_mock.get(AGE_LEVELS_URL, text=HEADER + "\n")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["bissen"]}
    )
    assert result["errors"] == {"base": "station_no_data"}
