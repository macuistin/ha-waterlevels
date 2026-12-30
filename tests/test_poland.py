"""Tests for Polish stations, read from IMGW-PIB's public data."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import aiohttp
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_LOCATION, CONF_RADIUS, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util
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
from custom_components.water_levels.countries.poland import PolandProvider
from custom_components.water_levels.countries.poland_api import (
    ICE_BY_CODE,
    ImgwApi,
    parse_ice,
    parse_station,
    parse_stations,
    parse_vegetation,
)
from custom_components.water_levels.kept_readings import STORAGE_KEY
from custom_components.water_levels.measurements import KINDS_OF_ICE
from custom_components.water_levels.stations import Station, stations_of
from custom_components.water_levels.thresholds import imgw_alarm_thresholds

from .common import coordinator as station_coordinator, device as station_device
from .flows import listed, options, pick, search

pytestmark = pytest.mark.usefixtures("every_country")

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
            "sensors_version": PolandProvider.sensors_version,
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
    assert station["extras"] == {}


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


EXTRAS = {
    "temperatura_wody": "4.5",
    "temperatura_wody_data_pomiaru": "2026-10-19 18:10:00",
    "zjawisko_lodowe": "3",
    "zjawisko_lodowe_data_pomiaru": "2026-10-19 08:00:00",
    "zjawisko_zarastania": "120",
    "zjawisko_zarastania_data_pomiaru": "2026-10-10 12:00:00",
}


def test_parse_station_reads_water_temperature_ice_and_vegetation() -> None:
    station = parse_station(station_json(**EXTRAS))
    assert station is not None
    extras = {key: reading.value for key, reading in station["extras"].items()}
    assert extras == {
        "water_temperature": 4.5,
        # Code 3 is ice along the banks
        "ice_cover": 3.0,
        # Code 120: submerged a third, floating two thirds, emergent none
        "submerged_vegetation_cover": 33.0,
        "floating_vegetation_cover": 67.0,
        "emergent_vegetation_cover": 0.0,
    }
    assert station["extras"]["ice_cover"].time.isoformat() == "2026-10-19T08:00:00+00:00"


@pytest.mark.parametrize(
    ("code", "kind"),
    [("0", "none"), ("3", "bank_ice"), ("9", "frazil_ice_jam"), ("42", "floating_ice")],
)
def test_ice_code_names_a_kind_of_ice(code: str, kind: str) -> None:
    assert ICE_BY_CODE[parse_ice(code, "2026-10-19 08:00:00").value] == kind


def test_every_ice_code_has_a_state_of_the_sensor() -> None:
    assert list(ICE_BY_CODE.values()) == KINDS_OF_ICE


@pytest.mark.parametrize("value", ["10", "11", "-1", "ice", None, True])
def test_odd_ice_codes_give_nothing(value: object) -> None:
    assert parse_ice(value, "2026-10-19 08:00:00") is None
    assert parse_ice("1", "never") is None


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ("0", (0, 0, 0)),
        (0, (0, 0, 0)),
        ("23", (0, 67, 100)),
        ("301", (100, 0, 33)),
    ],
)
def test_vegetation_code_digits_are_covers(code: object, expected: tuple[float, ...]) -> None:
    covers = parse_vegetation(code, "2026-10-10 12:00:00")
    assert tuple(reading.value for reading in covers.values()) == expected


@pytest.mark.parametrize("code", ["400", "1000", "x", "", None, True, 1.5])
def test_odd_vegetation_codes_give_nothing(code: object) -> None:
    assert parse_vegetation(code, "2026-10-10 12:00:00") == {}
    assert parse_vegetation("100", "never") == {}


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

    device = station_device(hass, f"pl_{REF}")
    assert device is not None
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
        await station_coordinator(entry).async_refresh()
    await hass.async_block_till_done()
    assert float(hass.states.get("sensor.przewozniki_water_level_trend").state) == pytest.approx(
        0.1
    )
    assert len(station_coordinator(entry)._seen.readings) == 3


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
    await station_coordinator(entry).async_refresh()
    await hass.async_block_till_done()

    level = hass.states.get("sensor.przewozniki_water_level")
    assert level.state == "2.29"
    assert level.attributes["last_reported"] == "2026-10-19T18:00:00+00:00"
    assert level.attributes["stale"] is True
    assert hass.states.get("binary_sensor.przewozniki_data_stale").state == "on"


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_extra_measurements_are_sensors(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_api(aioclient_mock, station_json(**EXTRAS))
    extras = [
        "water_temperature",
        "ice_cover",
        "submerged_vegetation_cover",
        "floating_vegetation_cover",
        "emergent_vegetation_cover",
    ]
    await _setup(hass, _entry(hass, available_sensors=["0001", "discharge", *extras]))
    # ice is from 10 hours before the frozen time, vegetation from nine days
    assert hass.states.get("sensor.przewozniki_water_temperature").state == "4.5"
    assert hass.states.get("sensor.przewozniki_ice_cover").state == "bank_ice"
    assert hass.states.get("sensor.przewozniki_submerged_vegetation_cover").state == "33.0"
    assert hass.states.get("sensor.przewozniki_floating_vegetation_cover").state == "67.0"
    assert hass.states.get("sensor.przewozniki_emergent_vegetation_cover").state == "0.0"
    # IMGW's attribution is on the new entities too
    assert (
        hass.states.get("sensor.przewozniki_water_temperature").attributes["attribution"]
        == IMGW_ATTRIBUTION
    )


async def test_rarely_wanted_extras_are_disabled_by_default(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    entity_registry: er.EntityRegistry,
) -> None:
    _mock_api(aioclient_mock, station_json(**EXTRAS))
    await _setup(hass, _entry(hass, available_sensors=["0001", "water_temperature", "ice_cover"]))
    assert hass.states.get("sensor.przewozniki_water_temperature").state == "4.5"
    entity_id = entity_registry.async_get_entity_id(
        "sensor", DOMAIN, f"{DOMAIN}_pl_{REF}_ice_cover"
    )
    assert entity_registry.async_get(entity_id).disabled_by is er.RegistryEntryDisabler.INTEGRATION


async def test_old_ice_and_vegetation_observations_show_unknown(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now
) -> None:
    _mock_api(aioclient_mock, station_json(**EXTRAS))
    entry = _entry(hass, available_sensors=["0001", "ice_cover", "floating_vegetation_cover"])
    await _setup(hass, entry)
    assert station_coordinator(entry).data["ice_cover"] == "bank_ice"

    # Three days on: past the two days an ice observation is good for, inside the 30 for plants
    frozen_now.tick(timedelta(days=3))
    await station_coordinator(entry).async_refresh()
    assert station_coordinator(entry).data["ice_cover"] is None
    assert station_coordinator(entry).data["floating_vegetation_cover"] == 67.0

    frozen_now.tick(timedelta(days=30))
    await station_coordinator(entry).async_refresh()
    assert station_coordinator(entry).data["floating_vegetation_cover"] is None


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_extras_are_kept_and_flagged_stale_through_an_outage(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now
) -> None:
    _mock_api(aioclient_mock, station_json(**EXTRAS))
    entry = _entry(hass, available_sensors=["0001", "water_temperature", "ice_cover"])
    await _setup(hass, entry)

    aioclient_mock.clear_requests()
    aioclient_mock.get(STATION_URL, exc=aiohttp.ClientError("down"))
    frozen_now.tick(timedelta(hours=4))
    await station_coordinator(entry).async_refresh()
    await hass.async_block_till_done()

    temperature = hass.states.get("sensor.przewozniki_water_temperature")
    assert temperature.state == "4.5"
    assert temperature.attributes["stale"] is True
    # An outage is not a reason to drop an observation that is still current
    assert hass.states.get("sensor.przewozniki_ice_cover").state == "bank_ice"


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_a_percentage_of_ice_kept_by_an_earlier_version_shows_unknown(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    hass_storage: dict[str, Any],
    frozen_now,
) -> None:
    seconds = dt_util.utcnow().timestamp()
    hass_storage[STORAGE_KEY] = {
        "version": 1,
        "key": STORAGE_KEY,
        "data": {f"pl_{REF}": {"0001": [seconds, 2.29], "ice_cover": [seconds, 30.0]}},
    }
    aioclient_mock.get(STATION_URL, exc=aiohttp.ClientError("down"))
    await _setup(hass, _entry(hass, available_sensors=["0001", "ice_cover"]))
    assert hass.states.get("sensor.przewozniki_water_level").state == "2.29"
    assert hass.states.get("sensor.przewozniki_ice_cover").state == "unknown"


async def test_a_station_whose_ice_code_was_dropped_gains_ice_cover(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    item = station_json(**{**EXTRAS, "zjawisko_lodowe": "42"})
    _mock_api(aioclient_mock, item)
    aioclient_mock.get(IMGW_BASE_URL, json=[item])
    entry = _entry(hass, available_sensors=["0001"], sensors_version=1)
    await _setup(hass, entry)
    assert station_coordinator(entry).data["ice_cover"] == "floating_ice"


async def test_poland_updates_every_15_minutes(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_api(aioclient_mock)
    entry = _entry(hass)
    await _setup(hass, entry)
    assert station_coordinator(entry).update_interval == timedelta(minutes=15)


# --- Adding ------------------------------------------------------------------------------

PRZEWOZNIKI = {CONF_LOCATION: {"latitude": 51.53, "longitude": 14.82, CONF_RADIUS: 5000}}


def _added(result: dict[str, Any]) -> Station:
    """The one station a finished flow created with its entry."""
    (subentry,) = stations_of(result["result"])
    return subentry


@pytest.mark.usefixtures("mock_setup_entry")
async def test_poland_creates_the_country_and_its_station(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    far = station_json(id_stacji="2", stacja="Far away", lat="53.0", lon="20.0")
    aioclient_mock.get(IMGW_BASE_URL, json=[station_json(), far])
    aioclient_mock.get(IMGW_STATION_URL.format(station=REF), json=[station_json()])
    result = await search(hass, "imgw", PRZEWOZNIKI)
    # The station outside the radius is not listed
    assert listed(result) == [f"imgw:{REF}"]
    assert "Skroda" in options(result)[0]["label"]

    result = await pick(hass, result["flow_id"], f"imgw:{REF}")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Water Levels"
    station = _added(result)
    assert station.unique_id == f"imgw_{REF}"
    assert station.data["station_name"] == "Przewoźniki"
    assert station.data["available_sensors"] == ["0001", "discharge"]
    assert station.data["station_info"]["levels"] == {"warning": 3.0, "alarm": 3.4}
    assert station.data["station_info"]["details"] == {
        "river": "Skroda",
        "voivodeship": "lubuskie",
    }


@pytest.mark.usefixtures("mock_setup_entry")
async def test_poland_adds_the_extra_measurements_the_station_has(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    item = station_json(
        przeplyw=None,
        temperatura_wody="4.5",
        temperatura_wody_data_pomiaru="2026-10-19 18:10:00",
        zjawisko_lodowe="0",
        zjawisko_lodowe_data_pomiaru="2026-10-19 08:00:00",
    )
    aioclient_mock.get(IMGW_BASE_URL, json=[item])
    aioclient_mock.get(IMGW_STATION_URL.format(station=REF), json=[item])
    result = await search(hass, "imgw", PRZEWOZNIKI)
    result = await pick(hass, result["flow_id"], f"imgw:{REF}")
    assert _added(result).data["available_sensors"] == ["0001", "water_temperature", "ice_cover"]


@pytest.mark.usefixtures("mock_setup_entry")
async def test_poland_station_that_has_stopped_reporting_is_refused(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(IMGW_BASE_URL, json=[station_json()])
    aioclient_mock.get(IMGW_STATION_URL.format(station=REF), json=[station_json(stan_wody=None)])
    result = await search(hass, "imgw", PRZEWOZNIKI)
    result = await pick(hass, result["flow_id"], f"imgw:{REF}")
    assert result["errors"] == {"base": "station_no_data"}
