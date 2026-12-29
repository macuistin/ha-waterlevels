"""One request for every station of a home, and the stations past the number it may have."""

from __future__ import annotations

from datetime import timedelta
from http import HTTPStatus

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

from custom_components.water_levels.service_api import (
    PASS_URL,
    READINGS_URL,
    Series,
    ServiceClient,
    Span,
)
from custom_components.water_levels.service_readings import SharedReadings

from .fake_service import FakeService

QUARTER = timedelta(minutes=15)
LEVEL, FLOW, OTHER = (
    Series("ea", station, sensor)
    for station, sensor in (("A", "level"), ("A", "flow"), ("B", "level"))
)
WEEK = Series("ea", "A", "level", Span.WEEK)


def _path(series: Series) -> str:
    return f"/v2/sources/ea/stations/{series.station}/series?sensor={series.sensor}"


@pytest.fixture
def shared(hass: HomeAssistant, service: FakeService) -> SharedReadings:
    service.series("ea", "A", "level", 1.0)
    service.series("ea", "A", "flow", 12.0)
    service.series("ea", "B", "level", 2.0)
    return SharedReadings(ServiceClient(hass))


async def _values(shared: SharedReadings, series: Series) -> list[float]:
    return [reading.value for reading in await shared.newest(series)]


async def test_the_first_station_asks_for_everything_that_is_due(
    shared: SharedReadings, service: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    shared.want([LEVEL, FLOW], QUARTER)
    shared.want([OTHER], timedelta(hours=1))
    values = [await _values(shared, series) for series in (LEVEL, FLOW, OTHER)]
    assert values == [[1.0], [12.0], [2.0]]
    assert service.questions == [
        {
            "stations": [
                {"source": "ea", "id": "A", "sensors": ["level", "flow"]},
                {"source": "ea", "id": "B", "sensors": ["level"]},
            ],
            "keeps": 0,
        }
    ]

    # A quarter of an hour later only one station is due
    frozen_now.tick(QUARTER)
    service.series("ea", "A", "level", 1.0, 1.1)
    assert await _values(shared, LEVEL) == [1.0, 1.1]
    assert service.rounds[1:] == [[_path(LEVEL), _path(FLOW)]]


async def test_the_week_comes_in_the_same_request(
    shared: SharedReadings, service: FakeService
) -> None:
    service.know(f"{_path(LEVEL)}&span=week", {"readings": [[1_792_000_000, 0.4]]})
    shared.want([LEVEL], QUARTER)
    shared.want([WEEK], timedelta(hours=6))
    assert await _values(shared, LEVEL) == [1.0]
    assert await _values(shared, WEEK) == [0.4]
    station = {"source": "ea", "id": "A", "sensors": ["level"], "week": ["level"]}
    assert service.questions == [{"stations": [station], "keeps": 0}]


async def test_what_the_service_puts_off_is_asked_again(
    shared: SharedReadings, service: FakeService
) -> None:
    service.puts_off = {_path(OTHER)}
    shared.want([LEVEL, OTHER], QUARTER)
    assert await _values(shared, OTHER) == [2.0]
    assert service.rounds == [[_path(LEVEL), _path(OTHER)], [_path(OTHER)]]


async def test_a_service_that_never_has_time_is_not_asked_for_ever(
    shared: SharedReadings, service: FakeService
) -> None:
    service.statuses[_path(OTHER)] = HTTPStatus.SERVICE_UNAVAILABLE
    service.always_puts_off = True
    shared.want([LEVEL, OTHER], QUARTER)
    assert await _values(shared, OTHER) == []
    assert len(service.rounds) == 3


async def test_a_station_that_fails_is_not_asked_for_over_and_over(
    shared: SharedReadings, service: FakeService
) -> None:
    service.statuses[_path(OTHER)] = HTTPStatus.BAD_GATEWAY
    shared.want([LEVEL, OTHER], QUARTER)
    for _ in range(3):
        assert await _values(shared, OTHER) == []
    assert len(service.rounds) == 1


async def test_an_outage_keeps_the_copies_held(
    shared: SharedReadings, service: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    shared.want([LEVEL], QUARTER)
    await shared.newest(LEVEL)
    service._mocker.clear_requests()
    service._mocker.post(READINGS_URL, status=500)
    frozen_now.tick(QUARTER)
    assert await _values(shared, LEVEL) == [1.0]


async def test_a_station_past_the_limit_is_read_twice_a_day(
    shared: SharedReadings, service: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    service.max_stations = 1
    shared.want([LEVEL], QUARTER)
    shared.want([OTHER], QUARTER)
    shared.always_read = 1
    assert await _values(shared, OTHER) == [2.0]
    for _ in range(47):
        frozen_now.tick(QUARTER)
        await shared.newest(LEVEL)
        await shared.newest(OTHER)
    # The hours for changes are kept for when they are needed
    assert service.asked().count(_path(OTHER)) == 1
    assert service.changing_hours_left == 1
    frozen_now.tick(QUARTER)
    await shared.newest(LEVEL)
    assert service.asked().count(_path(OTHER)) == 2
    assert service.asked().count(_path(LEVEL)) == 49


async def test_a_station_the_service_does_not_read_keeps_its_last_reading(
    shared: SharedReadings, service: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    service.max_stations = 1
    service.changing_hours_left = 1
    shared.want([LEVEL, OTHER], QUARTER)
    assert await _values(shared, OTHER) == [2.0]
    service.series("ea", "B", "level", 2.0, 2.1)
    frozen_now.tick(timedelta(hours=1))
    assert await _values(shared, OTHER) == [2.0]
    # It is not asked for again at once: the service won't read it now
    assert len(service.rounds) == 2


async def test_the_service_is_told_how_many_stations_the_home_had(
    shared: SharedReadings, service: FakeService
) -> None:
    service.max_stations = 1
    service.changing_hours_left = 0
    shared.want([LEVEL, OTHER], QUARTER)
    shared.always_read = 2
    shared._client.kept_stations = 2
    assert await _values(shared, OTHER) == [2.0]
    assert service.questions[0]["keeps"] == 2


async def test_a_slow_country_is_tried_again_soon_after_a_failure(
    shared: SharedReadings, service: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    oulu = Series("finland", "FI1", "level")
    shared.want([oulu], timedelta(hours=3))
    service.pass_refusal = AiohttpClientMockResponse("post", PASS_URL, status=503)
    assert await _values(shared, oulu) == []
    assert shared.next_try(oulu) == timedelta(minutes=15)
    frozen_now.tick(timedelta(minutes=15))
    assert await _values(shared, oulu) == []
    # Twice as long each time, and never longer than usual
    assert shared.next_try(oulu) == timedelta(minutes=30)

    service.pass_refusal = None
    service.series("finland", "FI1", "level", 1.5)
    frozen_now.tick(timedelta(minutes=30))
    assert await _values(shared, oulu) == [1.5]
    assert shared.next_try(oulu) == timedelta(hours=3)
