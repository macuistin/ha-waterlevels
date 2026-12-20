"""Tests for the United States, read from USGS with flood stages from NOAA."""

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
    CONF_AVAILABLE_SENSORS,
    CONF_ENTRY_KIND,
    CONF_SOURCE,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    DOMAIN,
    ENTRY_KIND_COUNTRY,
    NWPS_URL,
    SUBENTRY_STATION,
    USGS_URL,
)
from custom_components.water_levels.countries.usa.api import (
    UsgsApi,
    parse_continuous,
    parse_flood_stages,
    parse_gauges,
    parse_names,
    parse_sites,
    site_number,
    tidy_name,
)
from custom_components.water_levels.countries.usa.coordinator import flood_stage_thresholds
from custom_components.water_levels.country import station_coordinators

pytestmark = pytest.mark.usefixtures("real_countries")

LATEST_URL = f"{USGS_URL}/collections/latest-continuous/items"
CONTINUOUS_URL = f"{USGS_URL}/collections/continuous/items"
LOCATIONS_URL = f"{USGS_URL}/collections/monitoring-locations/items"
GAUGES_URL = f"{NWPS_URL}/gauges"
LITTLE_FALLS = "01646500"
CAMERON = "01653000"
NAMES = {
    "features": [
        {
            "properties": {
                "id": f"USGS-{LITTLE_FALLS}",
                "monitoring_location_name": "POTOMAC RIVER NEAR WASH, DC LITTLE FALLS PUMP STA",
                "state_name": "Maryland",
            }
        },
        {
            "properties": {
                "id": f"USGS-{CAMERON}",
                "monitoring_location_name": "CAMERON RUN AT ALEXANDRIA, VA",
                "state_name": "Virginia",
            }
        },
        {"properties": {"id": "USGS-1", "monitoring_location_name": ""}},
    ]
}


def _feature(site: str, parameter: str, time: str, value: object, unit: str | None = None) -> dict:
    return {
        "type": "Feature",
        "properties": {
            "monitoring_location_id": f"USGS-{site}",
            "parameter_code": parameter,
            "time": time,
            "value": str(value),
            "unit_of_measure": unit or ("ft" if parameter == "00065" else "ft^3/s"),
        },
        "geometry": {"type": "Point", "coordinates": [-77.1276, 38.9498]},
    }


LATEST = {
    "features": [
        _feature(LITTLE_FALLS, "00065", "2026-10-19T18:10:00+00:00", 3.75),
        _feature(LITTLE_FALLS, "00060", "2026-10-19T18:10:00+00:00", 7990),
        _feature(CAMERON, "00065", "2026-10-19T18:15:00+00:00", 3.89),
        {"properties": {"monitoring_location_id": "MD007-385839077055701"}},
        "junk",
    ]
}
# Feet and cubic feet per second, five minutes apart, rising
CONTINUOUS = {
    "features": [
        _feature(LITTLE_FALLS, "00065", f"2026-10-19T{h:02d}:{m:02d}:00+00:00", 3.0 + i * 0.25)
        for i, (h, m) in enumerate([(17, 0), (17, 30), (18, 0), (18, 10)])
    ]
    + [_feature(LITTLE_FALLS, "00060", "2026-10-19T18:10:00+00:00", 7990)]
    + [_feature(CAMERON, "00065", "2026-10-19T18:15:00+00:00", 3.89)]
}
GAUGE_LIST = {"gauges": [{"lid": "ABPV2"}, {"lid": "BRKM2"}, "junk", {}]}


def _gauge(usgs_id: str, **stages: float) -> dict[str, Any]:
    categories = {
        name: {"stage": stages.get(name, -9999), "flow": -9999}
        for name in ("major", "moderate", "minor", "action")
    }
    return {"usgsId": usgs_id, "flood": {"stageUnits": "ft", "categories": categories}}


BRKM2 = _gauge(LITTLE_FALLS, action=5, minor=10, moderate=12, major=14)


def _mock_stages(aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.get(GAUGES_URL, json=GAUGE_LIST)
    aioclient_mock.get(f"{GAUGES_URL}/ABPV2", json=_gauge("", minor=9))
    aioclient_mock.get(f"{GAUGES_URL}/BRKM2", json=BRKM2)


def _entry(hass: HomeAssistant, site: str, name: str, levels: dict[str, float] | None = None):
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="United States",
        unique_id="country_us",
        data={CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY, CONF_SOURCE: "us"},
        subentries_data=[
            {
                "data": {
                    CONF_STATION: site,
                    CONF_STATION_NAME: name,
                    CONF_AVAILABLE_SENSORS: ["0001", "discharge"],
                    "latitude": 38.95,
                    "longitude": -77.13,
                    CONF_STATION_INFO: {"details": {"state": "Maryland"}, "levels": levels or {}},
                },
                "subentry_type": SUBENTRY_STATION,
                "title": name,
                "unique_id": f"us_{site}",
            }
        ],
    )
    entry.add_to_hass(hass)
    return entry


# --- Parsing ------------------------------------------------------------------------------


def test_names_are_put_in_ordinary_capitals() -> None:
    assert tidy_name("POTOMAC RIVER NEAR WASH, DC LITTLE FALLS PUMP STA") == (
        "Potomac River near Wash, Dc Little Falls Pump Sta"
    )
    assert tidy_name("CAMERON RUN AT ALEXANDRIA, VA") == "Cameron Run at Alexandria, VA"


def test_site_number_needs_a_usgs_site() -> None:
    assert site_number("USGS-01646500") == "01646500"
    assert site_number("MD007-385839077055701") is None
    assert site_number(None) is None


def test_parse_continuous_converts_feet_and_cubic_feet() -> None:
    parsed = parse_continuous(CONTINUOUS)
    levels = parsed[LITTLE_FALLS]["00065"]
    assert [round(r.value, 3) for r in levels] == [0.914, 0.991, 1.067, 1.143]
    assert parsed[LITTLE_FALLS]["00060"][0].value == 226.252
    assert levels[-1].time == datetime(2026, 10, 19, 18, 10, tzinfo=UTC)


def test_parse_continuous_skips_what_it_cannot_use() -> None:
    odd = {
        "features": [
            _feature("1", "00065", "2026-10-19T18:10:00+00:00", "Ice"),
            _feature("1", "00065", "bad time", 1),
            _feature("1", "00065", "2026-10-19T18:10:00+00:00", 1, unit="fathoms"),
            _feature("1", "00010", "2026-10-19T18:10:00+00:00", 1),
            _feature("1", "00065", "2026-10-19T18:10:00+00:00", "nan"),
            _feature("1", "00065", "2026-10-19T18:10:00+00:00", 2, unit="m"),
        ]
    }
    assert parse_continuous(odd) == {
        "1": {"00065": [Reading(datetime(2026, 10, 19, 18, 10, tzinfo=UTC), 2.0)]}
    }
    assert parse_continuous(None) == {}


def test_parse_sites_and_names() -> None:
    assert parse_sites(LATEST) == {
        LITTLE_FALLS: (38.9498, -77.1276),
        CAMERON: (38.9498, -77.1276),
    }
    assert parse_sites({"features": [{"properties": {"monitoring_location_id": "USGS-1"}}]}) == {}
    assert parse_names(NAMES)[CAMERON] == {
        "name": "Cameron Run at Alexandria, VA",
        "state": "Virginia",
    }
    assert "1" not in parse_names(NAMES)


def test_parse_gauges_and_flood_stages() -> None:
    assert parse_gauges(GAUGE_LIST) == ["ABPV2", "BRKM2"]
    assert parse_gauges(None) == []
    usgs_id, levels = parse_flood_stages(BRKM2)
    assert usgs_id == LITTLE_FALLS
    assert levels == {"action": 1.524, "minor": 3.048, "moderate": 3.658, "major": 4.267}
    # A stage NOAA doesn't define is left out
    assert parse_flood_stages(_gauge("1", minor=9))[1] == {"minor": 2.743}
    assert parse_flood_stages(None) == ("", {})
    assert parse_flood_stages({"usgsId": "1", "flood": None}) == ("1", {})


def test_flood_stages_become_watch_alert_and_serious() -> None:
    assert flood_stage_thresholds({"action": 1.5, "minor": 3.0, "moderate": 3.6, "major": 4.2}) == {
        "watch": 1.5,
        "alert": 3.0,
        "serious": 3.6,
    }
    # Without an action stage, minor flooding is the first
    assert flood_stage_thresholds({"minor": 3.0, "moderate": 3.6, "major": 4.2}) == {
        "watch": 3.0,
        "alert": 3.6,
        "serious": 4.2,
    }
    assert flood_stage_thresholds({"minor": 3.0, "moderate": 3.6}) is None
    assert flood_stage_thresholds({}) is None


# --- The clients --------------------------------------------------------------------------


async def test_stations_near_joins_the_names_to_the_sites(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LATEST_URL, json=LATEST)
    aioclient_mock.get(LOCATIONS_URL, json=NAMES)
    stations = await UsgsApi(async_get_clientsession(hass)).stations_near(38.95, -77.1, 20)
    assert {s["station"]: s["name"] for s in stations} == {
        LITTLE_FALLS: "Potomac River near Wash, Dc Little Falls Pump Sta",
        CAMERON: "Cameron Run at Alexandria, VA",
    }
    assert stations[0]["state"] in {"Maryland", "Virginia"}
    query = aioclient_mock.mock_calls[0][1].query
    assert query["parameter_code"] == "00065,00060"
    west, south, east, north = (float(x) for x in query["bbox"].split(","))
    assert south < 38.95 < north
    assert west < -77.1 < east
    assert aioclient_mock.mock_calls[1][1].query["id"] == f"USGS-{LITTLE_FALLS},USGS-{CAMERON}"


async def test_pages_are_followed(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    second = f"{CONTINUOUS_URL}?cursor=abc"
    aioclient_mock.get(
        second, json={"features": [_feature(CAMERON, "00065", "2026-10-19T18:15:00+00:00", 4.0)]}
    )
    aioclient_mock.get(
        CONTINUOUS_URL,
        json={
            "features": [_feature(CAMERON, "00065", "2026-10-19T18:00:00+00:00", 3.9)],
            "links": [
                {"rel": "self", "href": "x"},
                "junk",
                {"rel": "next", "href": second},
            ],
        },
    )
    got = await UsgsApi(async_get_clientsession(hass)).recent(
        [CAMERON], datetime(2026, 10, 19, 14, 30, tzinfo=UTC)
    )
    assert len(got[CAMERON]["00065"]) == 2
    query = aioclient_mock.mock_calls[0][1].query
    assert query["time"] == "2026-10-19T14:30:00Z/.."
    assert query["monitoring_location_id"] == f"USGS-{CAMERON}"


async def test_sensors_say_what_a_site_has(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LATEST_URL, json=LATEST)
    api = UsgsApi(async_get_clientsession(hass))
    now = datetime(2026, 10, 19, 18, 30, tzinfo=UTC)
    assert await api.sensors(LITTLE_FALLS, now) == ["0001", "discharge"]
    assert await api.sensors(CAMERON, now) == ["0001"]
    with pytest.raises(StationNotFound):
        await api.sensors("99999999", now)
    with pytest.raises(StationNotFound):
        await api.sensors(LITTLE_FALLS, datetime(2026, 11, 30, tzinfo=UTC))


async def test_flood_stages_are_found_by_the_usgs_site(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _mock_stages(aioclient_mock)
    api = UsgsApi(async_get_clientsession(hass))
    found = await api.flood_stages(LITTLE_FALLS, 38.95, -77.13)
    assert found["lid"] == "BRKM2"
    assert found["levels"]["minor"] == 3.048
    assert await api.flood_stages("99999999", 38.95, -77.13) == {}


async def test_a_gauge_that_cannot_be_read_is_skipped(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(GAUGES_URL, json=GAUGE_LIST)
    aioclient_mock.get(f"{GAUGES_URL}/ABPV2", status=404)
    aioclient_mock.get(f"{GAUGES_URL}/BRKM2", json=BRKM2)
    found = await UsgsApi(async_get_clientsession(hass)).flood_stages(LITTLE_FALLS, 38.95, -77.13)
    assert found["lid"] == "BRKM2"


# --- A US station -------------------------------------------------------------------------


async def test_a_station_shows_its_level_flow_and_noaa_thresholds(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(CONTINUOUS_URL, json=CONTINUOUS)
    levels = {"action": 1.524, "minor": 3.048, "moderate": 3.658, "major": 4.267}
    entry = _entry(hass, LITTLE_FALLS, "Potomac River at Little Falls", levels)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    level = hass.states.get("sensor.potomac_river_at_little_falls_water_level")
    assert level.state == "1.143"
    assert hass.states.get("sensor.potomac_river_at_little_falls_discharge").state == "226.252"
    # 1.143 m is between the action stage and minor flooding, which are Watch and Alert
    assert hass.states.get("sensor.potomac_river_at_little_falls_flood_stage").state == "normal"
    info = hass.states.get("sensor.potomac_river_at_little_falls_station_information")
    assert info.state == "flood_stages"
    assert info.attributes["major_stage_m"] == 4.267
    assert info.attributes["default_serious_level_m"] == 3.658
    assert station_coordinators(entry)[0][1].data["trend_rate"] > 0


async def test_a_station_with_no_noaa_stages_has_unknown_thresholds(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(CONTINUOUS_URL, json=CONTINUOUS)
    entry = _entry(hass, LITTLE_FALLS, "Potomac River at Little Falls")
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.potomac_river_at_little_falls_flood_stage").state == "unknown"
    info = hass.states.get("sensor.potomac_river_at_little_falls_station_information")
    assert info.state == "fallback"


async def test_a_failed_feed_keeps_the_last_readings(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(CONTINUOUS_URL, json=CONTINUOUS)
    entry = _entry(hass, LITTLE_FALLS, "Potomac River at Little Falls")
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    aioclient_mock.clear_requests()
    aioclient_mock.get(CONTINUOUS_URL, exc=aiohttp.ClientError("down"))
    frozen_now.tick(timedelta(minutes=15))
    await station_coordinators(entry)[0][1].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.potomac_river_at_little_falls_water_level").state == "1.143"


async def test_a_site_with_no_reading_retries_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(CONTINUOUS_URL, json={"features": []})
    entry = _entry(hass, LITTLE_FALLS, "Potomac River at Little Falls")
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


# --- Adding a US station ------------------------------------------------------------------

AREA = {CONF_LOCATION: {"latitude": 38.95, "longitude": -77.13, CONF_RADIUS: 20000}}


async def _search(hass: HomeAssistant) -> str:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "us"})
    assert "public domain" in result["description_placeholders"]["licence"].lower()
    await hass.config_entries.flow.async_configure(result["flow_id"], {})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], AREA)
    assert result["step_id"] == "country_stations"
    return result["flow_id"]


async def test_a_station_is_added_with_its_noaa_flood_stages(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LATEST_URL, json=LATEST)
    aioclient_mock.get(LOCATIONS_URL, json=NAMES)
    _mock_stages(aioclient_mock)
    flow_id = await _search(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, {"stations": [LITTLE_FALLS]})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = result["result"].subentries.values()
    assert subentry.unique_id == f"us_{LITTLE_FALLS}"
    assert subentry.data[CONF_AVAILABLE_SENSORS] == ["0001", "discharge"]
    assert subentry.data[CONF_STATION_INFO] == {
        "details": {"state": "Maryland", "noaa_gauge": "BRKM2"},
        "levels": {"action": 1.524, "minor": 3.048, "moderate": 3.658, "major": 4.267},
    }


async def test_a_station_is_added_when_noaa_is_down(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LATEST_URL, json=LATEST)
    aioclient_mock.get(LOCATIONS_URL, json=NAMES)
    aioclient_mock.get(GAUGES_URL, status=503)
    flow_id = await _search(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, {"stations": [CAMERON]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = result["result"].subentries.values()
    assert subentry.data[CONF_STATION_INFO]["levels"] == {}


async def test_a_site_without_a_noaa_gauge_is_added_without_thresholds(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LATEST_URL, json=LATEST)
    aioclient_mock.get(LOCATIONS_URL, json=NAMES)
    aioclient_mock.get(GAUGES_URL, json={"gauges": []})
    flow_id = await _search(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, {"stations": [CAMERON]})
    (subentry,) = result["result"].subentries.values()
    assert subentry.data[CONF_STATION_INFO] == {"details": {"state": "Virginia"}, "levels": {}}


async def test_a_usgs_outage_stops_the_search(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LATEST_URL, status=500)
    with pytest.raises(WaterlevelError):
        await UsgsApi(async_get_clientsession(hass)).stations_near(38.95, -77.1, 20)


# --- Water quality readings ----------------------------------------------------------------

QUALITY = [
    ("00010", 7.5, "degC"),
    ("00020", 3.0, "degC"),
    ("00095", 406, "uS/cm"),
    ("00300", 11.2, "mg/l"),
    ("00400", 8.4, "pH Units"),
    ("63680", 3.9, "_FNU"),
]


def _quality_features(site: str) -> list[dict]:
    return [
        _feature(site, code, "2026-10-19T18:10:00+00:00", value, unit)
        for code, value, unit in QUALITY
    ]


def test_parse_continuous_reads_water_quality_in_known_units() -> None:
    features = [
        *_quality_features("1"),
        _feature("1", "00400", "2026-10-19T18:10:00+00:00", 7, "x"),
    ]
    parsed = parse_continuous({"features": features})["1"]
    assert {code: readings[0].value for code, readings in parsed.items()} == {
        "00010": 7.5,
        "00020": 3.0,
        "00095": 406.0,
        "00300": 11.2,
        "00400": 8.4,
        "63680": 3.9,
    }
    # A pH in an unknown unit is left out
    assert len(parsed["00400"]) == 1


async def test_sensors_include_the_water_quality_a_site_has(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    latest = {
        "features": [
            _feature("1", "00065", "2026-10-19T18:10:00+00:00", 3.75),
            *_quality_features("1"),
            # Old readings of a sensor that was taken away don't count
            _feature("1", "99999", "2026-10-19T18:10:00+00:00", 1),
        ]
    }
    latest["features"][4]["properties"]["time"] = "2019-05-27T20:00:00+00:00"
    aioclient_mock.get(LATEST_URL, json=latest)
    api = UsgsApi(async_get_clientsession(hass))
    sensors = await api.sensors("1", datetime(2026, 10, 19, 18, 30, tzinfo=UTC))
    assert sensors == [
        "0001",
        "water_temperature",
        "air_temperature",
        "conductivity",
        "ph",
        "turbidity",
    ]
    assert aioclient_mock.mock_calls[0][1].query["parameter_code"] == (
        "00065,00060,00010,00020,00095,00300,00400,63680"
    )


async def test_a_station_shows_its_water_quality(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    features = [*CONTINUOUS["features"], *_quality_features(LITTLE_FALLS)]
    aioclient_mock.get(CONTINUOUS_URL, json={"features": features})
    entry = _entry(hass, LITTLE_FALLS, "Potomac River at Little Falls")
    subentry = next(iter(entry.subentries.values()))
    hass.config_entries.async_update_subentry(
        entry,
        subentry,
        data={
            **subentry.data,
            CONF_AVAILABLE_SENSORS: [
                "0001",
                "discharge",
                "water_temperature",
                "oxygen",
                "ph",
                "turbidity",
            ],
        },
    )
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    prefix = "sensor.potomac_river_at_little_falls_"
    assert hass.states.get(f"{prefix}water_temperature").state == "7.5"
    assert hass.states.get(f"{prefix}ph").state == "8.4"
    assert hass.states.get(f"{prefix}turbidity") is None  # disabled by default
    registry = er.async_get(hass)
    assert registry.async_get(f"{prefix}turbidity").disabled_by is not None
    assert registry.async_get(f"{prefix}oxygen") is not None
    # Only the parameters the station has are asked for
    query = aioclient_mock.mock_calls[0][1].query
    assert query["parameter_code"] == "00065,00060,00010,00300,00400,63680"
