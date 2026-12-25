"""Tests for German stations, read from PEGELONLINE."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import aiohttp
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.water_levels.api import StationNotFound, WaterlevelError
from custom_components.water_levels.const import (
    DOMAIN,
    PEGELONLINE_MEASUREMENTS_URL,
    PEGELONLINE_STATION_URL,
    PEGELONLINE_STATIONS_URL,
)
from custom_components.water_levels.countries.germany.api import (
    PegelonlineApi,
    parse_current,
    parse_gauge_marks,
    parse_measurements,
    parse_station,
    parse_stations,
)
from custom_components.water_levels.thresholds import gauge_mark_thresholds

from .common import coordinator as station_coordinator, device as station_device

pytestmark = pytest.mark.usefixtures("real_countries")

NUMBER = "2730010"
STATION_URL = PEGELONLINE_STATION_URL.format(station=NUMBER)
LEVELS_URL = PEGELONLINE_MEASUREMENTS_URL.format(station=NUMBER, series="W")
# Cologne, with the readings in German summer time (UTC+2), as PEGELONLINE sends them
MARKS = [
    {"shortname": "M_I", "unit": "cm", "value": 620.0},
    {"shortname": "M_II", "unit": "cm", "value": 830.0},
    {"shortname": "MHW", "unit": "cm", "value": 725.0},
    {"shortname": "HHW", "unit": "cm", "value": 1069.0},
    {"shortname": "MNW", "unit": "cm", "value": 150.0},
    {"shortname": "GlW", "unit": "cm", "value": 139.0},
    {"shortname": "HSW", "unit": "m", "value": 1.0},
]


def station_json(*, marks: list[dict[str, Any]] | None = None, **changes: Any) -> dict[str, Any]:
    """A station as PEGELONLINE sends it, with a level, a flow and a temperature."""
    station: dict[str, Any] = {
        "uuid": "a6ee8177-107b-47dd-bcfd-30960ccc6e9c",
        "number": NUMBER,
        "shortname": "KÖLN",
        "longname": "KÖLN",
        "km": 688.0,
        "agency": "STANDORT KÖLN",
        "longitude": 6.9633,
        "latitude": 50.936949,
        "water": {"shortname": "RHEIN", "longname": "RHEIN"},
        "timeseries": [
            {
                "shortname": "Q",
                "unit": "m³/s",
                "currentMeasurement": {"timestamp": "2026-10-19T20:15:00+02:00", "value": 1660.0},
                "characteristicValues": [],
            },
            {
                "shortname": "W",
                "unit": "cm",
                "currentMeasurement": {"timestamp": "2026-10-19T20:15:00+02:00", "value": 267.0},
                "characteristicValues": MARKS if marks is None else marks,
            },
            {
                "shortname": "WT",
                "unit": "°C",
                "currentMeasurement": {"timestamp": "2026-10-19T20:15:00+02:00", "value": 4.7},
            },
        ],
    }
    return {**station, **changes}


RECENT = [
    {"timestamp": "2026-10-19T19:15:00+02:00", "value": 255.0},
    {"timestamp": "2026-10-19T19:30:00+02:00", "value": 258.0},
    {"timestamp": "2026-10-19T19:45:00+02:00", "value": 261.0},
    {"timestamp": "2026-10-19T20:00:00+02:00", "value": 264.0},
    {"timestamp": "2026-10-19T20:15:00+02:00", "value": 267.0},
]


def _mock_api(
    aioclient_mock: AiohttpClientMocker,
    *,
    station: dict[str, Any] | None = None,
    recent: list[dict[str, Any]] = RECENT,
    clear: bool = True,
) -> None:
    if clear:
        aioclient_mock.clear_requests()
    aioclient_mock.get(STATION_URL, json=station or station_json())
    aioclient_mock.get(LEVELS_URL, json=recent)


def _entry(hass: HomeAssistant, **data: Any) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=f"{DOMAIN}_pegelonline_{NUMBER}",
        title="Köln",
        data={
            "source": "pegelonline",
            "station": NUMBER,
            "station_name": "Köln",
            "available_sensors": ["0001", "discharge"],
            # Already looked at since the last change, so setup makes no second look
            "sensors_version": 2,
            "latitude": 50.936949,
            "longitude": 6.9633,
            "station_info": {
                "details": {"river": "Rhein", "river_km": 688.0},
                "levels": {"m_i": 6.2, "m_ii": 8.3, "mhw": 7.25},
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


def test_parse_station_converts_marks_to_metres() -> None:
    station = parse_station(station_json())
    assert station == {
        "station": NUMBER,
        "name": "Köln",
        "latitude": 50.936949,
        "longitude": 6.9633,
        "river": "Rhein",
        "river_km": 688.0,
        "agency": "STANDORT KÖLN",
        "has_flow": True,
        "reporting": True,
        "extras": ["water_temperature"],
        "gauge_marks": {"m_i": 6.2, "m_ii": 8.3, "mhw": 7.25, "hhw": 10.69, "mnw": 1.5},
    }


def test_parse_station_without_flow_or_reading() -> None:
    item = station_json()
    item["timeseries"] = [{"shortname": "W", "unit": "cm"}]
    station = parse_station(item)
    assert station is not None
    assert not station["has_flow"]
    assert not station["reporting"]
    assert station["gauge_marks"] == {}
    assert station["extras"] == []


def test_parse_station_keeps_mixed_case_names() -> None:
    station = parse_station(station_json(longname="Bad Honnef", water={"longname": "Rhein"}))
    assert station is not None
    assert (station["name"], station["river"]) == ("Bad Honnef", "Rhein")


@pytest.mark.parametrize(
    "item",
    [
        "junk",
        station_json(number=""),
        station_json(latitude=None),
        station_json(longitude=True),
        station_json(timeseries=[]),
        station_json(timeseries="junk"),
        station_json(timeseries=[{"shortname": "W", "unit": "m"}]),
    ],
)
def test_parse_station_skips_unusable_stations(item: object) -> None:
    assert parse_station(item) is None


def test_parse_station_defaults_the_name() -> None:
    station = parse_station(station_json(longname="", shortname="", water="x", km="far"))
    assert station is not None
    assert station["name"] == f"Station {NUMBER}"
    assert station["river"] == ""
    assert station["river_km"] is None


def test_parse_stations() -> None:
    assert [s["station"] for s in parse_stations([station_json(), {}, "junk"])] == [NUMBER]
    assert parse_stations({"message": "bad"}) == []


def test_parse_gauge_marks_ignores_odd_values() -> None:
    series = {"characteristicValues": [*MARKS, "junk", {"shortname": "M_I", "value": "x"}]}
    assert parse_gauge_marks(series)["m_i"] == 6.2
    assert "hsw" not in parse_gauge_marks(series)  # not in centimetres
    assert parse_gauge_marks({"characteristicValues": "junk"}) == {}


def test_parse_current_reads_level_in_metres() -> None:
    current = parse_current(station_json())
    assert current["W"].value == 2.67
    assert current["W"].time.isoformat() == "2026-10-19T18:15:00+00:00"
    assert current["Q"].value == 1660.0
    assert parse_current("junk") == {}
    odd = station_json(timeseries=[{"shortname": "W", "currentMeasurement": {"value": "x"}}])
    assert parse_current(odd) == {}
    odd = station_json(
        timeseries=[{"shortname": "W", "currentMeasurement": {"value": 1.0, "timestamp": "x"}}]
    )
    assert parse_current(odd) == {}


def _series(short_name: str, unit: str, value: float) -> dict[str, Any]:
    return {
        "shortname": short_name,
        "unit": unit,
        "currentMeasurement": {"timestamp": "2026-10-19T20:15:00+02:00", "value": value},
    }


EXTRA_SERIES_JSON = [
    _series("WT", "°C", 4.7),
    _series("LT", "°C", 11.2),
    _series("O2", "mg/l", 9.4),
    _series("PH", "--", 8.1),
    _series("VA", "m/s", 0.8),
    _series("DFH", "cm", 830.0),
]
# What a few gauges, on the coast and in the Bight, have besides
MORE_SERIES_JSON = [
    _series("LF", "µS/cm", 1565.0),
    _series("TR", "TE/F", 75.8),
    _series("WG", "m/s", 6.5),
    _series("WR", "Grad", 270.0),
    _series("HL", "%", 88.0),
    _series("SW", "m", 19976.0),
    _series("GRU", "m+NHN", -0.76),
    _series("V", "m³", 10622697.0),
    _series("SIGH", "cm", 152.2),
    _series("MAXH", "cm", 230.1),
    _series("TP", "1/100s", 573.6),
]


def test_parse_station_lists_every_extra_measurement_it_has() -> None:
    item = station_json()
    item["timeseries"] = [*item["timeseries"], *EXTRA_SERIES_JSON]
    station = parse_station(item)
    assert station is not None
    assert station["extras"] == [
        "water_temperature",
        "air_temperature",
        "oxygen",
        "ph",
        "water_speed",
        "clearance_height",
    ]


def test_parse_current_reads_the_coastal_and_weather_series() -> None:
    item = station_json()
    item["timeseries"] = [*item["timeseries"], *MORE_SERIES_JSON]
    station = parse_station(item)
    assert station is not None
    assert station["extras"] == [
        "water_temperature",
        "conductivity",
        "turbidity",
        "wind_speed",
        "wind_bearing",
        "humidity",
        "visibility",
        "groundwater_level",
        "stored_volume",
        "significant_wave_height",
        "max_wave_height",
        "wave_period",
    ]
    current = parse_current(item)
    assert {key: reading.value for key, reading in current.items() if key.islower()} == {
        "water_temperature": 4.7,
        "conductivity": 1565.0,
        "turbidity": 75.8,
        "wind_speed": 6.5,
        "wind_bearing": 270.0,
        "humidity": 88.0,
        "visibility": 19976.0,
        "groundwater_level": -0.76,
        "stored_volume": 10622697.0,
        # Centimetres as metres, and hundredths of a second as seconds
        "significant_wave_height": 1.522,
        "max_wave_height": 2.301,
        "wave_period": 5.736,
    }


def test_parse_current_reads_extras_in_the_sensors_units() -> None:
    item = station_json()
    item["timeseries"] = [*item["timeseries"], *EXTRA_SERIES_JSON]
    current = parse_current(item)
    assert {key: reading.value for key, reading in current.items() if key.islower()} == {
        "water_temperature": 4.7,
        "air_temperature": 11.2,
        "oxygen": 9.4,
        "ph": 8.1,
        "water_speed": 0.8,
        # 830 cm, as a height in metres
        "clearance_height": 8.3,
    }


def test_extras_in_another_unit_are_left_out() -> None:
    item = station_json()
    # Fahrenheit, or no reading at all, would be shown wrongly or not at all
    item["timeseries"] = [
        *item["timeseries"],
        _series("LT", "°F", 52.0),
        {"shortname": "O2", "unit": "mg/l"},
        _series("DFH", "m", 8.3),
    ]
    station = parse_station(item)
    assert station is not None
    assert station["extras"] == ["water_temperature", "oxygen"]
    current = parse_current(item)
    assert "air_temperature" not in current
    assert "oxygen" not in current
    assert "clearance_height" not in current


def test_parse_measurements() -> None:
    readings = parse_measurements(
        [RECENT[1], RECENT[0], "junk", {"value": 1}, {"value": "x"}], 0.01
    )
    assert [r.value for r in readings] == [2.55, 2.58]
    assert parse_measurements("junk") == []


# --- thresholds ------------------------------------------------------------------------


def test_gauge_marks_set_the_thresholds() -> None:
    assert gauge_mark_thresholds({"m_i": 6.2, "m_ii": 8.3}) == {
        "watch": 6.2,
        "alert": 7.25,
        "serious": 8.3,
    }
    # The highest navigable level stands in for Marke II, and the higher of the two is used
    assert gauge_mark_thresholds({"m_i": 3.0, "hsw": 5.0}) == {
        "watch": 3.0,
        "alert": 4.0,
        "serious": 5.0,
    }
    assert gauge_mark_thresholds({"m_i": 3.0, "m_ii": 4.0, "hsw": 5.0})["serious"] == 5.0


@pytest.mark.parametrize("levels", [{}, {"m_ii": 8.3}, {"m_i": 6.2}, {"m_i": 6.2, "m_ii": 6.2}])
def test_incomplete_marks_give_no_thresholds(levels: dict[str, float]) -> None:
    assert gauge_mark_thresholds(levels) is None


# --- the client ------------------------------------------------------------------------


async def test_api_errors(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:

    api = PegelonlineApi(async_get_clientsession(hass))
    aioclient_mock.get(STATION_URL, status=404)
    with pytest.raises(StationNotFound):
        await api.station(NUMBER)
    aioclient_mock.clear_requests()
    aioclient_mock.get(STATION_URL, exc=aiohttp.ClientError("down"))
    with pytest.raises(WaterlevelError):
        await api.current(NUMBER)
    aioclient_mock.clear_requests()
    aioclient_mock.get(STATION_URL, json=station_json(timeseries=[]))
    with pytest.raises(StationNotFound):
        await api.station(NUMBER)
    aioclient_mock.get(PEGELONLINE_STATIONS_URL, json=[station_json()])
    assert [s["station"] for s in await api.stations_near(50.9, 6.9, 10)] == [NUMBER]
    aioclient_mock.clear_requests()
    aioclient_mock.get(LEVELS_URL, json=RECENT)
    assert [r.value for r in await api.recent_levels(NUMBER, "PT3H")][-1] == 2.67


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

    device = station_device(hass, f"de_{NUMBER}")
    assert device is not None
    assert device.manufacturer == "WSV (PEGELONLINE)"
    assert device.model == "River gauge station"
    assert device.configuration_url == (
        f"https://www.pegelonline.wsv.de/gast/stammdaten?pegelnr={NUMBER}"
    )
    assert hass.states.get("sensor.koln_water_level").state == "2.67"
    assert hass.states.get("sensor.koln_discharge").state == "1660.0"
    # Marke I is 6.2 m, so 2.67 m is normal
    assert hass.states.get("sensor.koln_flood_stage").state == "normal"
    assert hass.states.get("number.koln_watch_level").state == "6.2"
    assert hass.states.get("number.koln_alert_level").state == "7.25"
    assert hass.states.get("number.koln_serious_level").state == "8.3"
    info = hass.states.get("sensor.koln_station_information")
    assert info.state == "gauge_marks"
    assert info.attributes["mark_i_level_m"] == 6.2
    assert info.attributes["mean_high_water_level_m"] == 7.25
    assert info.attributes["river"] == "Rhein"
    # 3 cm every 15 minutes
    assert float(hass.states.get("sensor.koln_water_level_trend").state) == pytest.approx(
        0.12, abs=0.01
    )
    # PEGELONLINE asks for no attribution
    assert "attribution" not in hass.states.get("sensor.koln_water_level").attributes


async def test_flood_stage_follows_the_marks(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    high = [{"timestamp": "2026-10-19T20:20:00+02:00", "value": 700.0}]
    _mock_api(aioclient_mock, recent=high)
    entry = _entry(hass)
    await _setup(hass, entry)
    assert hass.states.get("sensor.koln_flood_stage").state == "watch"
    assert hass.states.get("binary_sensor.koln_flood_alert").state == "on"


async def test_station_without_flow(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker):
    item = station_json()
    item["timeseries"] = [item["timeseries"][1]]
    _mock_api(aioclient_mock, station=item)
    await _setup(hass, _entry(hass, available_sensors=["0001"]))
    assert hass.states.get("sensor.koln_discharge") is None
    assert hass.states.get("sensor.koln_water_level").state == "2.67"


async def test_flow_missing_from_the_reply_is_unknown(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    item = station_json()
    item["timeseries"][0].pop("currentMeasurement")
    _mock_api(aioclient_mock, station=item)
    await _setup(hass, _entry(hass))
    assert hass.states.get("sensor.koln_discharge").state == STATE_UNKNOWN


async def test_station_without_marks_has_no_default_thresholds(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_api(aioclient_mock)
    await _setup(hass, _entry(hass, station_info={"details": {}, "levels": {}}))
    assert hass.states.get("sensor.koln_station_information").state == "fallback"
    assert hass.states.get("sensor.koln_flood_stage").state == STATE_UNKNOWN
    assert hass.states.get("binary_sensor.koln_flood_alert").state == STATE_UNKNOWN


async def test_newer_measurement_beats_the_station_reading(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    newer = [*RECENT, {"timestamp": "2026-10-19T20:20:00+02:00", "value": 270.0}]
    _mock_api(aioclient_mock, recent=newer)
    await _setup(hass, _entry(hass))
    assert hass.states.get("sensor.koln_water_level").state == "2.7"


async def test_failed_history_still_gives_the_current_level(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(STATION_URL, json=station_json())
    aioclient_mock.get(LEVELS_URL, exc=aiohttp.ClientError("down"))
    await _setup(hass, _entry(hass))
    assert hass.states.get("sensor.koln_water_level").state == "2.67"
    assert hass.states.get("sensor.koln_water_level_trend").state == STATE_UNKNOWN


async def test_nothing_ever_read_retries_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(STATION_URL, exc=aiohttp.ClientError("down"))
    aioclient_mock.get(LEVELS_URL, exc=aiohttp.ClientError("down"))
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
    assert hass.states.get("binary_sensor.koln_data_stale").state == "off"

    aioclient_mock.clear_requests()
    aioclient_mock.get(STATION_URL, exc=aiohttp.ClientError("down"))
    aioclient_mock.get(LEVELS_URL, exc=aiohttp.ClientError("down"))
    frozen_now.tick(timedelta(hours=4))
    await station_coordinator(entry).async_refresh()
    await hass.async_block_till_done()

    level = hass.states.get("sensor.koln_water_level")
    assert level.state == "2.67"
    assert level.attributes["last_reported"] == "2026-10-19T18:15:00+00:00"
    assert level.attributes["stale"] is True
    assert hass.states.get("binary_sensor.koln_data_stale").state == "on"


async def test_germany_updates_every_15_minutes(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_api(aioclient_mock)
    entry = _entry(hass)
    await _setup(hass, entry)
    assert station_coordinator(entry).update_interval == timedelta(minutes=15)
    assert not station_coordinator(entry).supports_redetect


async def test_extra_measurements_come_from_the_same_request(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    entity_registry: er.EntityRegistry,
) -> None:
    item = station_json()
    item["timeseries"] = [*item["timeseries"], *EXTRA_SERIES_JSON[1:]]
    _mock_api(aioclient_mock, station=item)
    extras = ["water_temperature", "air_temperature", "oxygen", "ph", "water_speed"]
    entry = _entry(
        hass,
        available_sensors=["0001", "discharge", *extras, "clearance_height"],
    )
    await _setup(hass, entry)

    # Water temperature, oxygen and pH are on by default
    assert hass.states.get("sensor.koln_water_temperature").state == "4.7"
    assert hass.states.get("sensor.koln_oxygen").state == "9.4"
    assert hass.states.get("sensor.koln_ph").state == "8.1"
    # The rest are disabled until the user wants them
    for key in ("air_temperature", "water_speed", "clearance_height"):
        entity_id = entity_registry.async_get_entity_id(
            "sensor", DOMAIN, f"{DOMAIN}_de_{NUMBER}_{key}"
        )
        assert entity_id, key
        assert (
            entity_registry.async_get(entity_id).disabled_by is er.RegistryEntryDisabler.INTEGRATION
        )
    data = station_coordinator(entry).data
    assert data["air_temperature"] == 11.2
    assert data["clearance_height"] == 8.3
    # No extra request: the station, then the level history
    assert aioclient_mock.call_count == 2


async def test_station_without_extras_has_no_extra_sensors(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_api(aioclient_mock)
    await _setup(hass, _entry(hass))
    assert hass.states.get("sensor.koln_water_temperature") is None


async def test_extras_are_kept_and_flagged_stale_through_an_outage(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now
) -> None:
    _mock_api(aioclient_mock)
    entry = _entry(hass, available_sensors=["0001", "discharge", "water_temperature"])
    await _setup(hass, entry)
    assert hass.states.get("sensor.koln_water_temperature").state == "4.7"

    aioclient_mock.clear_requests()
    aioclient_mock.get(STATION_URL, exc=aiohttp.ClientError("down"))
    aioclient_mock.get(LEVELS_URL, exc=aiohttp.ClientError("down"))
    frozen_now.tick(timedelta(hours=4))
    await station_coordinator(entry).async_refresh()
    await hass.async_block_till_done()

    temperature = hass.states.get("sensor.koln_water_temperature")
    assert temperature.state == "4.7"
    assert temperature.attributes["stale"] is True


def test_extras_in_a_known_alternative_unit_are_converted() -> None:
    item = station_json()
    # Some gauges report conductivity in mS/cm, water speed in cm/s and turbidity in FNU
    item["timeseries"] = [
        *item["timeseries"],
        _series("LF", "mS/cm", 1.5),
        _series("VA", "cm/s", 80.0),
        _series("TR", "FNU", 12.0),
    ]
    station = parse_station(item)
    assert station is not None
    assert station["extras"] == ["water_temperature", "water_speed", "conductivity", "turbidity"]
    current = parse_current(item)
    assert current["conductivity"].value == 1500.0
    assert current["water_speed"].value == 0.8
    assert current["turbidity"].value == 12.0


async def test_mean_low_water_is_the_default_low_water_level(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_api(aioclient_mock)
    entry = _entry(
        hass,
        station_info={"details": {}, "levels": {"m_i": 6.2, "m_ii": 8.3, "mnw": 3.0}},
    )
    await _setup(hass, entry)
    assert hass.states.get("number.koln_low_water_level").state == "3.0"
    # The level is 2.67 m, below the mean low water
    assert hass.states.get("binary_sensor.koln_low_water").state == "on"
    info = hass.states.get("sensor.koln_station_information")
    assert info.attributes["mean_low_water_level_m"] == 3.0


async def test_station_without_mean_low_water_has_no_low_water_level(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_api(aioclient_mock)
    await _setup(hass, _entry(hass))
    assert hass.states.get("number.koln_low_water_level").state == STATE_UNKNOWN
    assert hass.states.get("binary_sensor.koln_low_water").state == STATE_UNKNOWN


async def test_stations_already_added_get_their_mean_low_water(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The sensors_version refresh adds MNW without touching the flood thresholds."""
    _mock_api(aioclient_mock)
    aioclient_mock.get(PEGELONLINE_STATIONS_URL, json=[station_json()])
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Germany",
        unique_id="country_pegelonline",
        data={"entry_kind": "country", "source": "pegelonline"},
        subentries_data=[
            {
                "data": {
                    "station": NUMBER,
                    "station_name": "Köln",
                    "available_sensors": ["0001"],
                    "latitude": 50.936949,
                    "longitude": 6.9633,
                    "station_info": {"details": {}, "levels": {"m_i": 5.0, "m_ii": 9.0}},
                },
                "subentry_type": "station",
                "title": "Köln",
                "unique_id": f"pegelonline_{NUMBER}",
            }
        ],
    )
    entry.add_to_hass(hass)
    await _setup(hass, entry)
    assert hass.states.get("number.koln_low_water_level").state == "1.5"
    assert hass.states.get("binary_sensor.koln_low_water").state == "off"
    info = hass.states.get("sensor.koln_station_information")
    # The stored marks, not the ones from the new look, still set the flood thresholds
    assert info.attributes["mark_i_level_m"] == 5.0
