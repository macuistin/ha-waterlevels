"""What the integration reads of Switzerland itself, beside what the service gives."""

from __future__ import annotations

from datetime import datetime, timedelta
from http import HTTPStatus
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import CONF_LOCATION, CONF_RADIUS
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.water_levels.countries.existenz import (
    EXISTENZ_URL,
    PARAMS,
    parse_latest,
    parse_stations,
)
from custom_components.water_levels.stations import stations_of

from .common import coordinator, station
from .fake_service import NOW, FakeService
from .flows import configure, start
from .service_stations import set_up, shared_entry, stored_station

pytestmark = [
    pytest.mark.usefixtures("every_country"),
    pytest.mark.freeze_time(NOW + timedelta(minutes=1)),
]

LATEST = f"{EXISTENZ_URL}/latest"
LOCATIONS = f"{EXISTENZ_URL}/locations"
BRUGG = {"id": "2016", "name": "Brugg", "lat": 47.48, "lon": 8.19, "sensors": ["level"]}
NEAR_BRUGG = {CONF_LOCATION: {"latitude": 47.48, "longitude": 8.19, CONF_RADIUS: 60000}}


def _value(station_ref: str, parameter: str, value: Any, when: datetime = NOW) -> dict[str, Any]:
    return {"loc": station_ref, "par": parameter, "val": value, "timestamp": when.timestamp()}


def _place(name: str, lat: float, lon: float) -> dict[str, Any]:
    return {"details": {"name": name, "lat": lat, "lon": lon, "water-body-name": "Aare"}}


@pytest.fixture
def existenz(aioclient_mock: AiohttpClientMocker) -> AiohttpClientMocker:
    places = {
        "2016": _place("Brugg", 47.48, 8.19),
        "2081": _place("Pfäffikon", 47.36, 8.78),
        "9": {"details": {"name": "Nowhere"}},
        "10": "not a station",
    }
    values = [
        _value("2016", "height", 332.5),
        _value("2016", "oxygen", 11.19),
        _value("2016", "turbidity", 2.4),
        _value("2016", "acidity", 7.9, NOW - timedelta(days=30)),
        _value("2081", "height", 536.68),
    ]
    aioclient_mock.get(LOCATIONS, params=PARAMS, json={"payload": places})
    aioclient_mock.get(LATEST, params=PARAMS, json={"payload": values})
    return aioclient_mock


def _asked(mocker: AiohttpClientMocker, url: str) -> int:
    return sum(str(call[1]).startswith(url) for call in mocker.mock_calls)


async def _add(hass: HomeAssistant, ref: str) -> Any:
    flow_id = await start(hass, "ch")
    await configure(hass, flow_id, NEAR_BRUGG)
    return await configure(hass, flow_id, {"stations": [f"ch:{ref}"]})


async def test_the_quality_of_the_water_is_read_beside_the_service(
    hass: HomeAssistant, service: FakeService, existenz: AiohttpClientMocker
) -> None:
    service.stations("foen", BRUGG)
    service.series("foen", "2016", "level", 332.4)
    result = await _add(hass, "2016")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done(wait_background_tasks=True)
    (added,) = stations_of(result["result"])
    # A probe silent for a month is left out
    assert added.data["available_sensors"] == ["0001", "oxygen", "backscatter_turbidity"]
    assert added.data["measurements"] == {"0001": "level"}
    # The level is the service's
    assert hass.states.get("sensor.brugg_water_level").state == "332.4"
    assert hass.states.get("sensor.brugg_oxygen").state == "11.19"
    turbidity = er.async_get(hass).async_get("sensor.brugg_turbidity_backscatter")
    assert turbidity is not None
    assert turbidity.disabled


async def test_a_station_the_service_lacks_is_read_by_the_integration(
    hass: HomeAssistant,
    service: FakeService,
    existenz: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    service.stations("foen", BRUGG)
    result = await _add(hass, "2081")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done(wait_background_tasks=True)
    assert service.asked() == []
    assert hass.states.get("sensor.pfaffikon_water_level").state == "536.68"
    assert hass.states.get("sensor.pfaffikon_water_level_trend").state == "unknown"

    # The trend is worked out from the levels seen
    for hours in (1, 2):
        later = NOW + timedelta(hours=hours)
        level = 536.68 + hours / 10
        freezer.move_to(later)
        existenz.clear_requests()
        existenz.get(LATEST, json={"payload": [_value("2081", "height", level, later)]})
        await coordinator(result["result"]).async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.pfaffikon_water_level_trend").state == "0.1"


async def test_one_request_serves_every_station(
    hass: HomeAssistant, service: FakeService, existenz: AiohttpClientMocker
) -> None:
    service.stations("foen", BRUGG)
    sensors = {"available_sensors": ["oxygen"], "measurements": {}}
    stations = (stored_station("ch", ref, ref, **sensors) for ref in ("2016", "2081"))
    await set_up(hass, shared_entry(hass, *stations))
    assert _asked(existenz, LATEST) == 1


async def test_a_station_already_added_gains_it(
    hass: HomeAssistant, service: FakeService, existenz: AiohttpClientMocker
) -> None:
    service.stations("foen", BRUGG)
    service.series("foen", "2016", "level", 332.4)
    entry = shared_entry(hass, stored_station("ch", "2016", "Brugg", sensors_version=2))
    await set_up(hass, entry)
    assert "oxygen" in station(entry).data["available_sensors"]
    assert hass.states.get("sensor.brugg_oxygen").state == "11.19"


async def test_an_outage_keeps_the_last_reading(
    hass: HomeAssistant,
    service: FakeService,
    existenz: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    service.stations("foen", BRUGG)
    service.series("foen", "2016", "level", 332.4)
    entry = shared_entry(
        hass, stored_station("ch", "2016", "Brugg", available_sensors=["0001", "oxygen"])
    )
    await set_up(hass, entry)
    freezer.tick(timedelta(hours=1))
    existenz.clear_requests()
    existenz.get(LATEST, status=HTTPStatus.BAD_GATEWAY)
    await coordinator(entry).async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.brugg_oxygen").state == "11.19"


async def test_the_services_stations_can_be_added_without_it(
    hass: HomeAssistant, service: FakeService, aioclient_mock: AiohttpClientMocker
) -> None:
    for url in (LATEST, LOCATIONS):
        aioclient_mock.get(url, status=HTTPStatus.BAD_GATEWAY)
    service.stations("foen", BRUGG)
    service.series("foen", "2016", "level", 332.4)
    result = await _add(hass, "2016")
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize("status", [HTTPStatus.OK, HTTPStatus.BAD_GATEWAY])
async def test_a_station_with_nothing_to_read_waits_to_be_read(
    hass: HomeAssistant,
    service: FakeService,
    aioclient_mock: AiohttpClientMocker,
    status: HTTPStatus,
) -> None:
    places = {"2081": _place("Pfäffikon", 47.36, 8.78)}
    aioclient_mock.get(LOCATIONS, json={"payload": places})
    aioclient_mock.get(LATEST, json={"payload": []}, status=status)
    service.stations("foen", BRUGG)
    result = await _add(hass, "2081")
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert stations_of(result["result"])[0].data["to_read"] is True


def test_a_height_above_the_sea_goes_before_one_on_the_staff() -> None:
    values = [
        _value("520", "height_abs", 0.4),
        _value("520", "height", 524.01),
        _value("2282", "height_abs", 0.11),
        _value("2282", "flow_ls", 5.94),
        _value("2282", "oxygen", "high"),
        _value("2282", "wind", 3),
        "not a value",
    ]
    latest = parse_latest({"payload": values})
    assert latest["520"]["0001"].value == 524.01
    assert {key: reading.value for key, reading in latest["2282"].items()} == {
        "0001": 0.11,
        "discharge": 0.0059,
    }


def test_an_answer_that_is_not_what_we_know_gives_nothing() -> None:
    assert parse_latest([]) == {}
    assert parse_stations(None) == []
