"""Tests for Denmark, read from Danmarks Miljøportal's VanDa hydrometry API."""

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

from custom_components.water_levels.api import StationNotFound, WaterlevelError
from custom_components.water_levels.const import (
    CONF_AVAILABLE_SENSORS,
    CONF_ENTRY_KIND,
    CONF_MEASUREMENT_POINT,
    CONF_SENSORS_VERSION,
    CONF_SOURCE,
    CONF_STATION,
    CONF_STATION_NAME,
    DOMAIN,
    ENTRY_KIND_COUNTRY,
    SUBENTRY_STATION,
    VANDAH_URL,
)
from custom_components.water_levels.countries.denmark.api import (
    VandahApi,
    parse_results,
    parse_stations,
    utm32_to_wgs84,
)
from custom_components.water_levels.country import station_coordinators

pytestmark = pytest.mark.usefixtures("real_countries")

NOW = datetime(2026, 10, 19, 18, 30, tzinfo=UTC)
STATIONS_URL = f"{VANDAH_URL}/stations"
LEVELS_URL = f"{VANDAH_URL}/water-levels"
FLOWS_URL = f"{VANDAH_URL}/water-flows"
BATTERY_URL = f"{VANDAH_URL}/measurements/results/all"


def _exam(kind: int, latest: str | None) -> dict[str, Any]:
    return {"examinationTypeSc": kind, "latestResult": latest}


RECENT = "2026-10-19T18:10:00.00Z"
OLD = "2026-09-01T10:00:00.00Z"
STATIONS = [
    {
        "stationId": "21006846",
        "name": "Gudenå, Åstedbro",
        "locationType": "Vandløb",
        "location": {"x": 538230.0076, "y": 6195276.5817, "srid": "25832"},
        "measurementPoints": [
            {"number": 1, "examinations": [_exam(25, RECENT), _exam(27, RECENT), _exam(21, RECENT)]}
        ],
    },
    {
        "stationId": "45001611",
        "name": "Arreskov Sø",
        "locationType": "Sø",
        "location": {"x": 583699.87, "y": 6111475.88, "srid": "25832"},
        # The first point has nothing recent, so the second is used
        "measurementPoints": [
            {"number": 1, "examinations": [_exam(25, OLD)]},
            {"number": 2, "examinations": [_exam(25, RECENT), _exam(25, None)]},
            "junk",
            {"number": "x", "examinations": [_exam(25, RECENT)]},
        ],
    },
    {
        "stationId": "1",
        "name": "A borehole",
        "locationType": "Boring",
        "location": {"x": 538230, "y": 6195276, "srid": "25832"},
        "measurementPoints": [{"number": 1, "examinations": [_exam(25, RECENT)]}],
    },
    {
        "stationId": "2",
        "name": "Old stream",
        "locationType": "Vandløb",
        "location": {"x": 538230, "y": 6195276, "srid": "25832"},
        "measurementPoints": [{"number": 1, "examinations": [_exam(25, OLD)]}],
    },
    {
        "stationId": "3",
        "name": "Other grid",
        "locationType": "Vandløb",
        "location": {"x": 1, "y": 2, "srid": "4326"},
        "measurementPoints": [{"number": 1, "examinations": [_exam(25, RECENT)]}],
    },
    {"stationId": "4", "name": "No position", "locationType": "Vandløb"},
    {
        "stationId": "5",
        "name": "No numbers",
        "locationType": "Vandløb",
        "location": {"x": None, "y": 2, "srid": "25832"},
    },
    {
        "stationId": "6",
        "name": "Logger only",
        "locationType": "Vandløb",
        "location": {"x": 538230, "y": 6195276, "srid": "25832"},
        # A battery with no level or flow doesn't make a gauge
        "measurementPoints": ["junk", {"number": 1, "examinations": [_exam(42, RECENT)]}],
    },
    {
        "stationId": "7",
        "name": "Bæk, Logger",
        "locationType": "Vandløb",
        "location": {"x": 722000, "y": 6176000, "srid": "25832"},
        "measurementPoints": [
            {"number": 1, "examinations": [_exam(25, RECENT), _exam(42, RECENT)]}
        ],
    },
    "junk",
]


def _results(point: int, kind: int, unit: str, values: list[tuple[str, Any]]) -> list[Any]:
    return [
        {
            "stationId": "21006846",
            "results": [
                {
                    "measurementPointNumber": point,
                    "examinationTypeSc": kind,
                    "measurementDateTime": time,
                    "result": value,
                    "unit": unit,
                }
                for time, value in values
            ],
        }
    ]


# Newest first, as the service sends them
LEVELS = _results(
    1,
    25,
    "cm",
    [
        ("2026-10-19T18:10:00.00Z", 70.1),
        ("2026-10-19T18:00:00.00Z", 70.0),
        ("2026-10-19T17:50:00.00Z", 69.8),
        ("2026-10-19T17:40:00.00Z", 69.6),
        ("2026-10-19T17:20:00.00Z", 69.4),
        ("2026-10-19T17:30:00.00Z", None),
        ("junk", 1.0),
    ],
)
FLOWS = _results(1, 27, "l/s", [("2026-10-19T18:10:00.00Z", 3731.9)])
BATTERY = _results(
    1, 42, "volt", [("2026-10-19T18:10:00.00Z", 12.6), ("2026-10-19T17:10:00.00Z", 12.7)]
)


def _entry(hass: HomeAssistant, sensors: list[str] | None = None) -> Any:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Denmark",
        unique_id="country_dk",
        data={CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY, CONF_SOURCE: "dk"},
        subentries_data=[
            {
                "data": {
                    CONF_STATION: "21006846",
                    CONF_STATION_NAME: "Gudenå, Åstedbro",
                    CONF_AVAILABLE_SENSORS: sensors or ["0001", "discharge"],
                    CONF_SENSORS_VERSION: 2,
                    CONF_MEASUREMENT_POINT: 1,
                    "latitude": 55.9,
                    "longitude": 9.6,
                },
                "subentry_type": SUBENTRY_STATION,
                "title": "Gudenå, Åstedbro",
                "unique_id": "dk_21006846",
            }
        ],
    )
    entry.add_to_hass(hass)
    return entry


@pytest.mark.parametrize(
    ("easting", "northing", "latitude", "longitude"),
    [
        (538230.0076, 6195276.5817, 55.901417, 9.611425),
        (456950.4741, 6244954.8570, 56.347325, 8.303482),
        (722000.0, 6176000.0, 55.678938, 12.531131),
    ],
)
def test_utm_zone_32_becomes_latitude_and_longitude(
    easting: float, northing: float, latitude: float, longitude: float
) -> None:
    lat, lon = utm32_to_wgs84(easting, northing)
    assert lat == pytest.approx(latitude, abs=1e-5)
    assert lon == pytest.approx(longitude, abs=1e-5)


def test_stations_are_waters_with_a_recent_level_or_flow() -> None:
    stations = {s["station"]: s for s in parse_stations(STATIONS, NOW)}
    assert set(stations) == {"21006846", "45001611", "7"}
    assert stations["7"]["sensors"] == ["0001", "0003"]
    gudena = stations["21006846"]
    assert (gudena["point"], gudena["sensors"], gudena["river"]) == (
        1,
        ["0001", "discharge"],
        "Gudenå",
    )
    assert gudena["latitude"] == pytest.approx(55.9014, abs=1e-4)
    assert (stations["45001611"]["point"], stations["45001611"]["sensors"]) == (2, ["0001"])
    # A lake has no river
    assert stations["45001611"]["river"] == ""
    assert parse_stations(None, NOW) == []


def test_results_are_one_point_in_metres_and_cubic_metres_oldest_first() -> None:
    levels = parse_results(LEVELS, 1, 25, 0.01)
    assert [r.value for r in levels] == [0.694, 0.696, 0.698, 0.7, 0.701]
    assert levels[-1].time == datetime(2026, 10, 19, 18, 10, tzinfo=UTC)
    assert parse_results(FLOWS, 1, 27, 0.001)[0].value == 3.7319
    # Another point or kind of reading is left out
    assert parse_results(LEVELS, 2, 25, 0.01) == []
    assert parse_results(LEVELS, 1, 27, 0.01) == []
    assert parse_results(None, 1, 25, 0.01) == []


async def test_a_failed_request_is_a_waterlevel_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(STATIONS_URL, status=500)
    with pytest.raises(WaterlevelError):
        await VandahApi(async_get_clientsession(hass)).stations(NOW)


async def test_a_station_needs_a_recent_reading(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LEVELS_URL, json=LEVELS)
    aioclient_mock.get(FLOWS_URL, json=[])
    api = VandahApi(async_get_clientsession(hass))
    assert await api.sensors(("21006846", 1), ["0001", "discharge"], NOW) == ["0001"]
    with pytest.raises(StationNotFound):
        await api.sensors(("21006846", 1), ["discharge"], NOW)


async def test_a_station_shows_its_readings_trend_and_the_attribution(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    entity_registry: er.EntityRegistry,
) -> None:
    aioclient_mock.get(LEVELS_URL, json=LEVELS)
    aioclient_mock.get(FLOWS_URL, json=FLOWS)
    aioclient_mock.get(BATTERY_URL, json=BATTERY)
    entry = _entry(hass, ["0001", "discharge", "0003"])
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert aioclient_mock.mock_calls[-1][1].query["examinationTypeSc"] == "42"
    battery = entity_registry.async_get("sensor.gudena_astedbro_battery_voltage")
    assert battery is not None
    assert battery.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    level = hass.states.get("sensor.gudena_astedbro_water_level")
    assert level.state == "0.701"
    assert "danske offentlige data" in level.attributes["attribution"]
    assert hass.states.get("sensor.gudena_astedbro_discharge").state == "3.7319"
    assert float(hass.states.get("sensor.gudena_astedbro_water_level_trend").state) > 0


async def test_a_failed_request_keeps_the_last_reading(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(LEVELS_URL, json=LEVELS)
    aioclient_mock.get(FLOWS_URL, json=FLOWS)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    aioclient_mock.clear_requests()
    aioclient_mock.get(LEVELS_URL, exc=aiohttp.ClientError("down"))
    aioclient_mock.get(FLOWS_URL, status=500)
    frozen_now.tick(timedelta(minutes=15))
    await station_coordinators(entry)[0][1].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.gudena_astedbro_water_level").state == "0.701"
    assert hass.states.get("sensor.gudena_astedbro_discharge").state == "3.7319"


async def test_a_station_with_no_readings_retries_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(LEVELS_URL, json=[])
    aioclient_mock.get(FLOWS_URL, json=[])
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def _search(hass: HomeAssistant) -> Any:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "dk"})
    assert result["description_placeholders"]["licence"] == "Danish public data terms of use"
    await hass.config_entries.flow.async_configure(result["flow_id"], {})
    area = {CONF_LOCATION: {"latitude": 55.9, "longitude": 9.6, CONF_RADIUS: 30000}}
    return await hass.config_entries.flow.async_configure(result["flow_id"], area)


async def test_a_station_is_added_from_a_search(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(STATIONS_URL, json=STATIONS)
    aioclient_mock.get(LEVELS_URL, json=LEVELS)
    aioclient_mock.get(FLOWS_URL, json=FLOWS)
    result = await _search(hass)
    options = result["data_schema"].schema["stations"].config["options"]
    assert [o["value"] for o in options] == ["21006846"]

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["21006846"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = result["result"].subentries.values()
    assert subentry.unique_id == "dk_21006846"
    assert subentry.data[CONF_AVAILABLE_SENSORS] == ["0001", "discharge"]
    assert subentry.data[CONF_MEASUREMENT_POINT] == 1
    assert subentry.data["station_info"]["details"] == {"water_body": "Gudenå"}


async def test_a_station_with_no_recent_reading_cannot_be_added(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(STATIONS_URL, json=STATIONS)
    result = await _search(hass)
    aioclient_mock.get(LEVELS_URL, json=[])
    aioclient_mock.get(FLOWS_URL, json=[])
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["21006846"]}
    )
    assert result["errors"] == {"base": "station_no_data"}
