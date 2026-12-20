"""Tests for Wales, read from Natural Resources Wales with the user's own API key."""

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

from custom_components.water_levels.api import StationNotFound, WaterlevelAuthError, WaterlevelError
from custom_components.water_levels.const import (
    CONF_AVAILABLE_SENSORS,
    CONF_ENTRY_KIND,
    CONF_SOURCE,
    CONF_STATION,
    CONF_STATION_NAME,
    DOMAIN,
    ENTRY_KIND_COUNTRY,
    NRW_URL,
    SUBENTRY_STATION,
)
from custom_components.water_levels.countries.wales.api import NrwApi, parse_stations
from custom_components.water_levels.country import station_coordinators

pytestmark = pytest.mark.usefixtures("real_countries")

NOW = datetime(2026, 10, 19, 18, 30, tzinfo=UTC)
KEY = "wales-key"
URL = f"{NRW_URL}/StationData"


def _station(station: int, name: str, value: Any, time: str | None, **extra: Any) -> dict[str, Any]:
    return {
        "stationId": station,
        "titleEn": name,
        "coordinates": {"latitude": 51.5, "longitude": -3.2},
        "statusEN": "Online",
        "parameters": [
            {
                "parameter": 1,
                "paramNameEN": "River Level",
                "latestValue": value,
                "latestTime": time,
            }
        ],
    } | extra


RECENT = "2026-10-19T18:15:00Z"
STATIONS = [
    _station(72939, "Cardiff Bute Park", 1.25, RECENT),
    _station(1, "Text value", "0.5", RECENT),
    _station(2, "Stopped", 1.0, "2026-01-01T00:00:00Z"),
    _station(3, "No reading", None, None),
    _station(4, "No position", 1.0, RECENT, coordinates=None),
    {
        "stationId": 5,
        "titleEn": "Rain only",
        "coordinates": {"latitude": 51.5, "longitude": -3.2},
        "parameters": [{"paramNameEN": "Rainfall", "latestValue": 1.0, "latestTime": RECENT}],
    },
    _station(6, "Bad value", "wet", RECENT),
    _station(7, "Infinite", float("inf"), RECENT),
    {"stationId": None},
    "junk",
]


def _entry(hass: HomeAssistant) -> Any:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Wales",
        unique_id="country_nrw",
        data={CONF_ENTRY_KIND: ENTRY_KIND_COUNTRY, CONF_SOURCE: "nrw", "api_key": KEY},
        subentries_data=[
            {
                "data": {
                    CONF_STATION: "72939",
                    CONF_STATION_NAME: "Cardiff Bute Park",
                    CONF_AVAILABLE_SENSORS: ["0001"],
                    "latitude": 51.5,
                    "longitude": -3.2,
                },
                "subentry_type": SUBENTRY_STATION,
                "title": "Cardiff Bute Park",
                "unique_id": "nrw_72939",
            }
        ],
    )
    entry.add_to_hass(hass)
    return entry


def test_stations_are_rivers_with_a_position() -> None:
    everything = {s["station"]: s for s in parse_stations(STATIONS)}
    assert set(everything) == {"72939", "1", "2", "3", "6", "7"}
    assert everything["72939"]["reading"].value == 1.25
    assert everything["1"]["reading"].value == 0.5
    assert everything["3"]["reading"] is None
    assert everything["6"]["reading"] is None
    assert everything["72939"]["name"] == "Cardiff Bute Park"
    assert parse_stations(None) == []


def test_a_search_leaves_out_stations_that_have_stopped() -> None:
    recent = {s["station"] for s in parse_stations(STATIONS, NOW)}
    assert recent == {"72939", "1"}


async def test_the_key_is_sent_in_a_header(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(URL, json=STATIONS)
    await NrwApi(async_get_clientsession(hass), lambda: KEY).check_key()
    assert aioclient_mock.mock_calls[0][3]["Ocp-Apim-Subscription-Key"] == KEY


async def test_a_refused_key_is_an_auth_error_but_a_used_up_quota_is_not(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    api = NrwApi(async_get_clientsession(hass), lambda: KEY)
    aioclient_mock.get(URL, status=401)
    with pytest.raises(WaterlevelAuthError):
        await api.check_key()
    aioclient_mock.clear_requests()
    aioclient_mock.get(URL, status=403, json={"message": "Out of call volume quota."})
    with pytest.raises(WaterlevelError) as caught:
        await api.check_key()
    assert not isinstance(caught.value, WaterlevelAuthError)


async def test_a_station_needs_a_recent_level(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(URL, json=STATIONS)
    api = NrwApi(async_get_clientsession(hass), lambda: KEY)
    assert (await api.station("72939"))["name"] == "Cardiff Bute Park"
    with pytest.raises(StationNotFound):
        await api.station("3")
    with pytest.raises(StationNotFound):
        await api.station("999")


async def test_a_station_shows_its_reading_trend_and_the_attribution(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(URL, json=STATIONS)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    level = hass.states.get("sensor.cardiff_bute_park_water_level")
    assert level.state == "1.25"
    assert "Natural Resources Wales" in level.attributes["attribution"]
    assert aioclient_mock.mock_calls[0][3]["Ocp-Apim-Subscription-Key"] == KEY
    assert aioclient_mock.call_count == 1


async def test_a_failed_request_keeps_the_last_reading(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(URL, json=STATIONS)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    aioclient_mock.clear_requests()
    aioclient_mock.get(URL, exc=aiohttp.ClientError("down"))
    frozen_now.tick(timedelta(minutes=15))
    await station_coordinators(entry)[0][1].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.cardiff_bute_park_water_level").state == "1.25"


async def test_a_station_missing_from_the_list_retries_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(URL, json=[])
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_a_refused_key_asks_for_a_new_one(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, frozen_now: Any
) -> None:
    aioclient_mock.get(URL, json=STATIONS)
    entry = _entry(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)

    aioclient_mock.clear_requests()
    aioclient_mock.get(URL, status=401)
    frozen_now.tick(timedelta(minutes=15))
    await station_coordinators(entry)[0][1].async_refresh()
    await hass.async_block_till_done()
    (flow,) = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert flow["context"]["source"] == "reauth"


async def test_a_welsh_station_is_added_after_the_key(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "country"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"country": "nrw"})
    assert result["description_placeholders"]["licence"] == "Open Government Licence v3.0"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["step_id"] == "country_credentials"

    aioclient_mock.get(URL, json=STATIONS)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"api_key": KEY})
    area = {CONF_LOCATION: {"latitude": 51.5, "longitude": -3.2, CONF_RADIUS: 30000}}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], area)
    options = result["data_schema"].schema["stations"].config["options"]
    assert {o["value"] for o in options} == {"72939", "1"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"stations": ["72939"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["api_key"] == KEY
    (subentry,) = result["result"].subentries.values()
    assert subentry.unique_id == "nrw_72939"


async def test_a_shared_fetch_raises_a_refused_key_but_keeps_data_through_an_outage(
    hass: HomeAssistant,
) -> None:
    from custom_components.water_levels.country import SharedFetch

    answers: list[Any] = [{"a": 1}, WaterlevelError("down"), WaterlevelAuthError("refused")]

    async def fetch() -> dict[str, int]:
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer  # type: ignore[no-any-return]  # the list holds results and errors

    shared: SharedFetch[dict[str, int]] = SharedFetch(fetch, {})
    assert await shared.get() == {"a": 1}
    shared._fetched = None
    # An outage keeps the last copy
    assert await shared.get() == {"a": 1}
    shared._fetched = None
    with pytest.raises(WaterlevelAuthError):
        await shared.get()
