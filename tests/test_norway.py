"""Tests for Norway, read from NVE's HydAPI with the user's own API key."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import aiohttp
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.water_levels.api import StationNotFound, WaterlevelAuthError, WaterlevelError
from custom_components.water_levels.const import (
    CONF_AVAILABLE_SENSORS,
    CONF_ENTRY_KIND,
    CONF_SOURCE,
    CONF_STATION,
    CONF_STATION_NAME,
    DOMAIN,
    ENTRY_KIND_COUNTRY,
    NVE_URL,
    SUBENTRY_STATION,
)
from custom_components.water_levels.countries.norway.api import (
    NveApi,
    parse_observations,
    parse_series,
)
from custom_components.water_levels.country import station_coordinators
from custom_components.water_levels.diagnostics import async_get_config_entry_diagnostics

pytestmark = pytest.mark.usefixtures("real_countries")

NOW = datetime(2026, 10, 19, 18, 30, tzinfo=UTC)
KEY = "secret-key"
SERIES_URL = f"{NVE_URL}/Series"
OBSERVATIONS_URL = f"{NVE_URL}/Observations"
PARAMETERS_URL = f"{NVE_URL}/Parameters"


def _serie(station: str, parameter: int, end: str | None, **extra: Any) -> dict[str, Any]:
    return {
        "stationId": station,
        "stationName": f"Station {station}",
        "parameter": parameter,
        "serieTo": end,
        "latitude": 60.1,
        "longitude": 10.2,
    } | extra


RECENT = "2026-10-19T17:00:00Z"
SERIES = {
    "data": [
        _serie("6.10.0", 1000, RECENT),
        _serie("6.10.0", 1001, None),
        _serie("6.10.0", 1003, RECENT),
        _serie("6.10.0", 1000, RECENT),
        # Only a discharge
        _serie("12.209.0", 1001, RECENT, stationName=" Fossen "),
        # Stopped reporting
        _serie("1.1.0", 1000, "2026-01-01T00:00:00Z"),
        # Only a temperature, so nothing to show
        _serie("2.2.0", 1003, RECENT),
        # Not a parameter we read, no position, no id, junk
        _serie("3.3.0", 1004, RECENT),
        _serie("4.4.0", 1000, RECENT, latitude=None),
        _serie("", 1000, RECENT),
        "junk",
    ]
}


def _obs(parameter: int, unit: str, values: list[tuple[str, Any]]) -> dict[str, Any]:
    return {
        "stationId": "6.10.0",
        "parameter": parameter,
        "unit": unit,
        "observations": [{"time": time, "value": value} for time, value in values],
    }


OBSERVATIONS = {
    "data": [
        _obs(
            1000,
            "m",
            [
                ("2026-10-19T16:00:00Z", 1.2),
                ("2026-10-19T17:00:00Z", 1.3),
                ("2026-10-19T15:00:00Z", 1.1),
                ("2026-10-19T14:00:00Z", None),
                ("junk", 9.0),
            ],
        ),
        _obs(1001, "m³/s", [("2026-10-19T17:00:00Z", 12.5)]),
        _obs(1003, "°C", [("2026-10-19T17:00:00Z", 6.5)]),
        # A unit we don't know is left out
        _obs(1000, "ft", [("2026-10-19T17:00:00Z", 99.0)]),
        "junk",
    ]
}


def _entry(hass: HomeAssistant, sensors: list[str] | None = None) -> Any:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Norway",
        unique_id="country_no",
        data={CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY, CONF_SOURCE: "no", "api_key": KEY},
        subentries_data=[
            {
                "data": {
                    CONF_STATION: "6.10.0",
                    CONF_STATION_NAME: "Station 6.10.0",
                    CONF_AVAILABLE_SENSORS: sensors or ["0001", "discharge", "water_temperature"],
                    "latitude": 60.1,
                    "longitude": 10.2,
                },
                "subentry_type": SUBENTRY_STATION,
                "title": "Station 6.10.0",
                "unique_id": "no_6.10.0",
            }
        ],
    )
    entry.add_to_hass(hass)
    return entry


def test_stations_have_a_recent_level_or_discharge() -> None:
    stations = {s["station"]: s for s in parse_series(SERIES, NOW)}
    assert set(stations) == {"6.10.0", "12.209.0"}
    assert stations["6.10.0"]["sensors"] == ["0001", "discharge", "water_temperature"]
    assert stations["12.209.0"]["sensors"] == ["discharge"]
    assert stations["12.209.0"]["name"] == "Fossen"
    assert parse_series(None, NOW) == []


def test_observations_are_converted_and_sorted() -> None:
    found = parse_observations(OBSERVATIONS)
    assert [r.value for r in found["0001"]] == [1.1, 1.2, 1.3]
    assert found["discharge"][0].value == 12.5
    assert found["water_temperature"][0].value == 6.5
    assert parse_observations(None) == {}
    # Centimetres and litres a second become metres and cubic metres a second
    converted = parse_observations(
        {
            "data": [
                _obs(1000, "cm", [(RECENT, 150.0)]),
                _obs(1001, "l/s", [(RECENT, 2500.0)]),
            ]
        }
    )
    assert (converted["0001"][0].value, converted["discharge"][0].value) == (1.5, 2.5)


async def test_the_key_is_sent_in_a_header(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(PARAMETERS_URL, json={"data": []})
    await NveApi(async_get_clientsession(hass), lambda: KEY).check_key()
    assert aioclient_mock.mock_calls[0][3]["X-API-Key"] == KEY


@pytest.mark.parametrize("status", [401, 403])
async def test_a_refused_key_is_an_auth_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, status: int
) -> None:
    aioclient_mock.get(PARAMETERS_URL, status=status)
    with pytest.raises(WaterlevelAuthError):
        await NveApi(async_get_clientsession(hass), lambda: KEY).check_key()


async def test_stations_are_asked_for_one_parameter_at_a_time(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """HydAPI's Series call takes a single parameter, and refuses a list of them."""
    level = {"stationId": "6.10.0", "stationName": "A", "latitude": 60.0, "longitude": 10.0}
    aioclient_mock.get(
        f"{SERIES_URL}?Parameter=1000", json={"data": [{**level, "parameter": 1000}]}
    )
    aioclient_mock.get(
        f"{SERIES_URL}?Parameter=1001", json={"data": [{**level, "parameter": 1001}]}
    )
    aioclient_mock.get(f"{SERIES_URL}?Parameter=1003", json={"data": []})
    stations = await NveApi(async_get_clientsession(hass), lambda: KEY).stations(NOW)

    assert [s["sensors"] for s in stations] == [["0001", "discharge"]]
    asked = [call[1].query for call in aioclient_mock.mock_calls]
    assert [q["Parameter"] for q in asked] == ["1000", "1001", "1003"]
    assert all(q["DataFrom"] == "2026-10-12T18:30:00Z" for q in asked)


async def test_a_failed_request_is_a_waterlevel_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(SERIES_URL, status=500)
    api = NveApi(async_get_clientsession(hass), lambda: KEY)
    with pytest.raises(WaterlevelError) as caught:
        await api.stations(NOW)
    assert not isinstance(caught.value, WaterlevelAuthError)


async def test_a_station_needs_a_recent_level_or_discharge(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(OBSERVATIONS_URL, json=OBSERVATIONS)
    api = NveApi(async_get_clientsession(hass), lambda: KEY)
    assert await api.sensors("6.10.0") == ["0001", "discharge", "water_temperature"]
    aioclient_mock.clear_requests()
    aioclient_mock.get(OBSERVATIONS_URL, json={"data": [_obs(1003, "°C", [(RECENT, 5.0)])]})
    with pytest.raises(StationNotFound):
        await api.sensors("6.10.0")


async def test_a_station_shows_its_readings_trend_and_the_attribution(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(OBSERVATIONS_URL, json=OBSERVATIONS)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    level = hass.states.get("sensor.station_6_10_0_water_level")
    assert level.state == "1.3"
    assert "NLOD" in level.attributes["attribution"]
    assert hass.states.get("sensor.station_6_10_0_discharge").state == "12.5"
    assert hass.states.get("sensor.station_6_10_0_water_temperature").state == "6.5"
    assert float(hass.states.get("sensor.station_6_10_0_water_level_trend").state) > 0
    assert aioclient_mock.mock_calls[0][3]["X-API-Key"] == KEY


async def test_a_failed_request_keeps_the_last_reading(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(OBSERVATIONS_URL, json=OBSERVATIONS)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    aioclient_mock.clear_requests()
    aioclient_mock.get(OBSERVATIONS_URL, exc=aiohttp.ClientError("down"))
    frozen_now.tick(timedelta(minutes=30))
    await station_coordinators(entry)[0][1].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.station_6_10_0_water_level").state == "1.3"


async def test_a_station_with_no_readings_retries_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(OBSERVATIONS_URL, json={"data": []})
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_a_refused_key_at_setup_asks_for_a_new_one(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(OBSERVATIONS_URL, status=401)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_ERROR
    (flow,) = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert flow["context"]["source"] == "reauth"


async def test_a_key_refused_later_asks_for_a_new_one(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(OBSERVATIONS_URL, json=OBSERVATIONS)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)

    aioclient_mock.clear_requests()
    aioclient_mock.get(OBSERVATIONS_URL, status=403)
    frozen_now.tick(timedelta(minutes=30))
    await station_coordinators(entry)[0][1].async_refresh()
    await hass.async_block_till_done()
    (flow,) = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert flow["context"]["source"] == "reauth"


async def test_diagnostics_hide_the_key(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(OBSERVATIONS_URL, json=OBSERVATIONS)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["entry"]["data"]["api_key"] == "**REDACTED**"
    assert KEY not in str(diagnostics)
