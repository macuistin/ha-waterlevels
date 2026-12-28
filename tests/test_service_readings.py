"""One round of requests for every station of a home, within the service's allowance."""

from __future__ import annotations

from datetime import timedelta
from http import HTTPStatus

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
import pytest

from custom_components.water_levels.service_api import BATCH_SIZE, ServiceClient, series_path
from custom_components.water_levels.service_readings import SharedReadings

from .fake_service import FakeService

QUARTER = timedelta(minutes=15)
LEVEL, FLOW, OTHER = (
    series_path("ea", station, sensor)
    for station, sensor in (("A", "level"), ("A", "flow"), ("B", "level"))
)


@pytest.fixture
def shared(hass: HomeAssistant, service: FakeService) -> SharedReadings:
    service.series("ea", "A", "level", 1.0)
    service.series("ea", "A", "flow", 12.0)
    service.series("ea", "B", "level", 2.0)
    return SharedReadings(ServiceClient(hass))


async def _values(shared: SharedReadings, path: str) -> list[float]:
    return [reading.value for reading in await shared.newest(path)]


async def test_the_first_station_asks_for_everything_that_is_due(
    shared: SharedReadings, service: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    shared.want([LEVEL, FLOW], QUARTER)
    shared.want([OTHER], timedelta(hours=1))
    assert [await _values(shared, path) for path in (LEVEL, FLOW, OTHER)] == [[1.0], [12.0], [2.0]]
    assert len(service.batches) == 1

    # A quarter of an hour later only two of them are due
    frozen_now.tick(QUARTER)
    service.series("ea", "A", "level", 1.0, 1.1)
    assert await _values(shared, LEVEL) == [1.0, 1.1]
    assert [question["path"] for question in service.batches[1]] == [LEVEL, FLOW]
    # The one that hasn't changed is told apart by its ETag, and its copy is kept
    assert await _values(shared, FLOW) == [12.0]


async def test_what_the_service_puts_off_is_asked_again(
    hass: HomeAssistant, service: FakeService
) -> None:
    shared = SharedReadings(ServiceClient(hass))
    service.series("ea", "A", "level", 1.0)
    service.series("ea", "B", "level", 2.0)
    service.statuses[OTHER] = HTTPStatus.SERVICE_UNAVAILABLE
    answer = service._answer

    def _answer_then_recover(question: dict[str, str]) -> dict[str, object]:
        given = answer(question)
        if question["path"] == OTHER:
            service.statuses.clear()
        return given

    service._answer = _answer_then_recover  # type: ignore[method-assign]
    shared.want([LEVEL, OTHER], QUARTER)
    assert await _values(shared, OTHER) == [2.0]
    assert service.asked() == [LEVEL, OTHER, OTHER]


async def test_a_station_that_fails_is_not_asked_for_over_and_over(
    shared: SharedReadings, service: FakeService
) -> None:
    service.statuses[OTHER] = HTTPStatus.BAD_GATEWAY
    shared.want([LEVEL, OTHER], QUARTER)
    for _ in range(3):
        assert await _values(shared, OTHER) == []
    # Once with the others, once on its own, and not again until it is due
    assert service.asked() == [LEVEL, OTHER, OTHER]


async def test_an_outage_keeps_the_copies_held(
    shared: SharedReadings, service: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    shared.want([LEVEL], QUARTER)
    await shared.newest(LEVEL)
    service.known_passes.clear()
    service._mocker.clear_requests()
    service._mocker.post("https://api.waterlevels.stream/v1/batch", status=500)
    frozen_now.tick(QUARTER)
    assert await _values(shared, LEVEL) == [1.0]


async def test_many_series_are_read_more_slowly(
    shared: SharedReadings, service: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    # 90 series fit in the allowance once every 29 minutes
    paths = [LEVEL, *(series_path("ea", str(at), "level") for at in range(89))]
    for path in paths[1:]:
        service.know(path, {"readings": []})
    shared.want(paths, QUARTER)
    await shared.newest(LEVEL)
    assert len(service.batches) == 5
    assert max(len(batch) for batch in service.batches) == BATCH_SIZE
    frozen_now.tick(QUARTER)
    await shared.newest(LEVEL)
    assert len(service.batches) == 5
    frozen_now.tick(QUARTER)
    await shared.newest(LEVEL)
    assert len(service.batches) == 10
