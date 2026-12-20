"""Tests for Slovenia, read from ARSO's latest river data."""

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
    ARSO_URL,
    CONF_AVAILABLE_SENSORS,
    CONF_ENTRY_KIND,
    CONF_SOURCE,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    DOMAIN,
    ENTRY_KIND_COUNTRY,
    SUBENTRY_STATION,
)
from custom_components.water_levels.countries.slovenia.api import ArsoApi, parse_feed
from custom_components.water_levels.country import station_coordinators

pytestmark = pytest.mark.usefixtures("real_countries")

# 19:00 CET is 18:00 UTC, so the tests' time of 18:30 UTC is half an hour later
FEED = """<?xml version="1.0" encoding="UTF-8"?>
<arsopodatki verzija="1.5"><vir>Agencija RS za okolje</vir>
<postaja sifra="1060" wgs84_dolzina="15.9953" wgs84_sirina="46.68124" kota_0="202.35">
<reka>Mura</reka><merilno_mesto>Gornja Radgona I</merilno_mesto>
<ime_kratko>Mura - Gor. Radgona I</ime_kratko><datum>2026-10-19 20:00</datum>
<datum_cet>2026-10-19 19:00</datum_cet><vodostaj>55</vodostaj><pretok>44.8</pretok>
<prvi_vv_pretok>600.0</prvi_vv_pretok><drugi_vv_pretok>905.0</drugi_vv_pretok>
<tretji_vv_pretok>1180.0</tretji_vv_pretok><temp_vode>5.2</temp_vode></postaja>
<postaja sifra="8080" wgs84_dolzina="15.1" wgs84_sirina="46.2" kota_0="x">
<reka>Drava</reka><merilno_mesto>Borl I</merilno_mesto><ime_kratko></ime_kratko>
<datum_cet>2026-10-19 19:00</datum_cet><vodostaj>65</vodostaj><pretok></pretok>
<prvi_vv_vodostaj>289</prvi_vv_vodostaj><drugi_vv_vodostaj>470</drugi_vv_vodostaj>
<tretji_vv_vodostaj>517</tretji_vv_vodostaj><temp_vode>!!</temp_vode></postaja>
<postaja sifra="9000" wgs84_dolzina="15.0" wgs84_sirina="46.0"><reka>Sava</reka>
<merilno_mesto>Only flow</merilno_mesto><datum_cet>2026-10-19 19:00</datum_cet>
<pretok>12.5</pretok></postaja>
<postaja sifra="9100" wgs84_dolzina="15.0" wgs84_sirina="46.0"><reka>Sava</reka>
<merilno_mesto>Only a temperature</merilno_mesto><datum_cet>2026-10-19 19:00</datum_cet>
<temp_vode>6.0</temp_vode></postaja>
<postaja sifra="9200" wgs84_dolzina="15.0" wgs84_sirina="46.0"><reka>Sava</reka>
<merilno_mesto>No time</merilno_mesto><vodostaj>10</vodostaj></postaja>
<postaja sifra="9300"><reka>Sava</reka><merilno_mesto>No position</merilno_mesto></postaja>
<postaja wgs84_dolzina="15.0" wgs84_sirina="46.0"><reka>Sava</reka></postaja>
</arsopodatki>"""
NOW = datetime(2026, 10, 19, 18, 30, tzinfo=UTC)


def _entry(hass: HomeAssistant, station: str = "1060", info: dict[str, Any] | None = None) -> Any:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Slovenia",
        unique_id="country_arso",
        data={CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY, CONF_SOURCE: "arso"},
        subentries_data=[
            {
                "data": {
                    CONF_STATION: station,
                    CONF_STATION_NAME: "Mura - Gor. Radgona I",
                    CONF_AVAILABLE_SENSORS: ["0001", "discharge", "water_temperature"],
                    "latitude": 46.68,
                    "longitude": 15.99,
                    CONF_STATION_INFO: info or {},
                },
                "subentry_type": SUBENTRY_STATION,
                "title": "Mura - Gor. Radgona I",
                "unique_id": f"arso_{station}",
            }
        ],
    )
    entry.add_to_hass(hass)
    return entry


def test_the_file_is_read_in_metres_and_utc() -> None:
    stations = {s["station"]: s for s in parse_feed(FEED)}
    # No position, no id and the garbled ones are left out; a station with no time has no readings
    assert set(stations) == {"1060", "8080", "9000", "9100", "9200"}
    mura = stations["1060"]
    assert mura["name"] == "Mura - Gor. Radgona I"
    assert mura["water_body"] == "Mura"
    assert (mura["latitude"], mura["longitude"]) == (46.68124, 15.9953)
    readings = mura["readings"]
    assert readings["0001"].value == 0.55
    assert readings["0001"].time == datetime(2026, 10, 19, 18, 0, tzinfo=UTC)
    assert readings["discharge"].value == 44.8
    assert readings["water_temperature"].value == 5.2
    assert mura["levels"] == {}
    assert mura["details"] == {
        "water_body": "Mura",
        "gauge_zero_elevation_m": 202.35,
        "flood_flow_1_m3s": 600.0,
        "flood_flow_2_m3s": 905.0,
        "flood_flow_3_m3s": 1180.0,
    }
    assert stations["9200"]["readings"] == {}
    assert parse_feed("not xml") == []


def test_flood_levels_are_metres_and_a_missing_name_is_built() -> None:
    borl = {s["station"]: s for s in parse_feed(FEED)}["8080"]
    assert borl["levels"] == {"vv1": 2.89, "vv2": 4.7, "vv3": 5.17}
    assert borl["name"] == "Drava Borl I"
    # A bad value is left out and so is a gauge zero that isn't a number
    assert set(borl["readings"]) == {"0001"}
    assert "gauge_zero_elevation_m" not in borl["details"]


async def test_a_failed_request_is_a_waterlevel_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(ARSO_URL, status=500)
    with pytest.raises(WaterlevelError):
        await ArsoApi(async_get_clientsession(hass)).feed()


async def test_a_file_with_no_stations_is_a_waterlevel_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(ARSO_URL, text="<arsopodatki></arsopodatki>")
    with pytest.raises(WaterlevelError):
        await ArsoApi(async_get_clientsession(hass)).feed()


async def test_a_station_needs_a_recent_level_or_flow(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(ARSO_URL, text=FEED)
    api = ArsoApi(async_get_clientsession(hass))
    station = await api.check("1060", NOW)
    assert station["sensors"] == ["0001", "discharge", "water_temperature"]
    # A station with only a flow is kept
    assert (await api.check("9000", NOW))["sensors"] == ["discharge"]
    with pytest.raises(StationNotFound):
        await api.check("1060", datetime(2026, 12, 1, tzinfo=UTC))
    # A temperature alone, a station with no time and one that isn't there have nothing to show
    for missing in ("9100", "9200", "1"):
        with pytest.raises(StationNotFound):
            await api.check(missing, NOW)


async def test_a_station_shows_its_readings_and_the_attribution(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(ARSO_URL, text=FEED)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    level = hass.states.get("sensor.mura_gor_radgona_i_water_level")
    assert level.state == "0.55"
    assert "ARSO" in level.attributes["attribution"]
    assert hass.states.get("sensor.mura_gor_radgona_i_discharge").state == "44.8"
    assert hass.states.get("sensor.mura_gor_radgona_i_water_temperature").state == "5.2"
    # No flood levels are published for this gauge
    assert hass.states.get("sensor.mura_gor_radgona_i_station_information").state == "fallback"


async def test_published_flood_levels_become_the_thresholds(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(ARSO_URL, text=FEED)
    entry = _entry(hass, info={"levels": {"vv1": 0.4, "vv2": 0.6}})
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    coordinator = station_coordinators(entry)[0][1]
    assert coordinator.default_thresholds() == (
        {"watch": 0.4, "alert": 0.6, "serious": None},
        "alarm_levels",
    )
    info = hass.states.get("sensor.mura_gor_radgona_i_station_information")
    assert info.state == "alarm_levels"
    assert info.attributes["flood_level_1_m"] == 0.4
    assert hass.states.get("sensor.mura_gor_radgona_i_flood_stage").state == "watch"


async def test_a_failed_request_keeps_the_last_reading(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(ARSO_URL, text=FEED)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    aioclient_mock.clear_requests()
    aioclient_mock.get(ARSO_URL, exc=aiohttp.ClientError("down"))
    frozen_now.tick(timedelta(minutes=30))
    await station_coordinators(entry)[0][1].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.mura_gor_radgona_i_water_level").state == "0.55"


async def test_a_station_missing_from_the_file_retries_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(ARSO_URL, text=FEED)
    entry = _entry(hass, station="777")
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def _search(hass: HomeAssistant) -> Any:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "arso"})
    assert (
        result["description_placeholders"]["licence"]
        == "Slovenian public sector information re-use rules"
    )
    await hass.config_entries.flow.async_configure(result["flow_id"], {})
    area = {CONF_LOCATION: {"latitude": 46.3, "longitude": 15.5, CONF_RADIUS: 100000}}
    return await hass.config_entries.flow.async_configure(result["flow_id"], area)


async def test_a_station_is_added_from_a_search(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    frozen_now.move_to(NOW)
    aioclient_mock.get(ARSO_URL, text=FEED)
    result = await _search(hass)
    options = result["data_schema"].schema["stations"].config["options"]
    assert {o["value"] for o in options} == {"1060", "8080", "9000"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["8080"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = result["result"].subentries.values()
    assert subentry.unique_id == "arso_8080"
    assert subentry.data[CONF_AVAILABLE_SENSORS] == ["0001"]
    assert subentry.data[CONF_STATION_INFO]["levels"] == {"vv1": 2.89, "vv2": 4.7, "vv3": 5.17}
    assert subentry.data[CONF_STATION_INFO]["details"] == {"water_body": "Drava"}


async def test_a_station_with_no_recent_value_cannot_be_added(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(ARSO_URL, text=FEED)
    result = await _search(hass)
    # By December the file's October readings are more than a week old
    frozen_now.move_to("2026-12-01T00:00:00Z")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["1060"]}
    )
    assert result["errors"] == {"base": "station_no_data"}
