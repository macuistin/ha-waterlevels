"""Asking the Water Levels service: the pass, the limits, batches and answers that fail."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from http import HTTPStatus
from typing import Any

import aiohttp
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
    AiohttpClientMockResponse,
)

from custom_components.water_levels.api import Reading, StationNotFound, WaterlevelError
from custom_components.water_levels.service_api import (
    BATCH_URL,
    LIMITS_URL,
    PASS_URL,
    STORAGE_KEY,
    ServiceClient,
    ServiceFull,
    async_get_service,
    in_batches,
    parse_readings,
    series_path,
)

from .fake_service import NOW, FakeService

LEVEL = series_path("ea", "3400TH", "level")
STATION = {"id": "3400TH", "name": "Kingston", "lat": 51.4, "lon": -0.3, "sensors": ["level"]}


async def test_the_first_question_asks_for_a_pass_and_keeps_it(
    hass: HomeAssistant, service: FakeService, hass_storage: dict[str, Any]
) -> None:
    service.stations("ea", STATION)
    client = ServiceClient(hass)
    assert await client.stations("ea") == [STATION]
    assert await client.stations("ea") == [STATION]
    # A first pass is asked for with nothing that says who asks
    assert service.pass_headers == [None]
    assert hass_storage[STORAGE_KEY]["data"]["pass"] == "pass-1"

    # After a restart the stored pass is used
    service.series("ea", "3400TH", "level", 1.5)
    assert (await ServiceClient(hass).series(LEVEL))[-1] == Reading(NOW, 1.5)
    assert service.passes == 1


async def test_the_list_of_stations_is_read_again_after_an_hour(
    hass: HomeAssistant, service: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    service.stations("ea", STATION)
    client = ServiceClient(hass)
    await client.stations("ea")
    service.stations("ea")
    assert await client.stations("ea") == [STATION]
    frozen_now.tick(timedelta(minutes=61))
    assert await client.stations("ea") == []


async def test_a_pass_that_ends_soon_is_renewed(
    hass: HomeAssistant, service: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    client = ServiceClient(hass)
    await client.batch({})
    frozen_now.tick(timedelta(days=19))
    await client.batch({})
    assert service.pass_headers == [None]
    frozen_now.tick(timedelta(days=2))
    service.expires += timedelta(days=30)
    await client.batch({})
    # It is renewed with the old one, so the service knows it is the same home
    assert service.pass_headers == [None, "Bearer pass-1"]


async def test_a_pass_that_cannot_be_renewed_is_used_until_it_ends(
    hass: HomeAssistant, service: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    client = ServiceClient(hass)
    await client.batch({})
    service.pass_refusal = AiohttpClientMockResponse("post", PASS_URL, status=503)
    frozen_now.tick(timedelta(days=25))
    await client.batch({})
    assert len(service.batches) == 2
    frozen_now.tick(timedelta(days=6))
    with pytest.raises(WaterlevelError):
        await client.batch({})


async def test_a_pass_the_service_forgot_is_replaced(
    hass: HomeAssistant, service: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    client = ServiceClient(hass)
    await client.batch({})
    service.known_passes.clear()
    await client.batch({})
    assert service.pass_headers == [None, None]

    # The same when it is due to be renewed
    service.known_passes.clear()
    frozen_now.tick(timedelta(days=25))
    await client.batch({})
    assert service.pass_headers[2:] == ["Bearer pass-2", None]


async def test_a_pass_replaced_meanwhile_is_not_replaced_again(
    hass: HomeAssistant, service: FakeService
) -> None:
    client = ServiceClient(hass)
    old = await client._current_pass()
    new = await client._replace_pass(old)
    assert await client._replace_pass(old) is new
    assert service.passes == 2


async def test_a_full_service_says_so_and_is_not_asked_at_once_again(
    hass: HomeAssistant, service: FakeService, frozen_now: FrozenDateTimeFactory
) -> None:
    service.pass_refusal = AiohttpClientMockResponse(
        "post", PASS_URL, status=403, json={"error": "installations_full"}
    )
    client = ServiceClient(hass)
    for _ in range(3):
        with pytest.raises(ServiceFull):
            await client.stations("ea")
    assert len(service.pass_headers) == 1

    service.pass_refusal = None
    service.stations("ea", STATION)
    frozen_now.tick(timedelta(minutes=2))
    assert await client.stations("ea") == [STATION]


async def test_another_refusal_is_an_error(hass: HomeAssistant, service: FakeService) -> None:
    service.pass_refusal = AiohttpClientMockResponse(
        "post", PASS_URL, status=403, json={"error": "account_revoked"}
    )
    with pytest.raises(WaterlevelError) as raised:
        await ServiceClient(hass).stations("ea")
    assert not isinstance(raised.value, ServiceFull)


@pytest.mark.parametrize("given", [{}, {"pass": "p"}, {"pass": "p", "expiresAt": "soon"}])
async def test_a_pass_in_another_form_is_an_error(
    hass: HomeAssistant, service: FakeService, given: dict[str, Any]
) -> None:
    service.pass_refusal = AiohttpClientMockResponse("post", PASS_URL, json=given)
    with pytest.raises(WaterlevelError):
        await ServiceClient(hass).stations("ea")


async def test_the_pass_is_forgotten(
    hass: HomeAssistant, service: FakeService, hass_storage: dict[str, Any]
) -> None:
    client = async_get_service(hass)
    assert async_get_service(hass) is client
    await client.batch({})
    await client.async_forget_pass()
    assert STORAGE_KEY not in hass_storage
    await client.batch({})
    assert service.pass_headers == [None, None]


async def test_a_batch_gives_the_answers_that_came(
    hass: HomeAssistant, service: FakeService
) -> None:
    paths = [series_path("ea", "3400TH", sensor) for sensor in ("level", "flow", "bad", "slow")]
    service.series("ea", "3400TH", "level", 1.0, 1.5)
    service.know(paths[2], {"readings": "none"})
    service.statuses[paths[3]] = HTTPStatus.SERVICE_UNAVAILABLE
    client = ServiceClient(hass)
    answers = await client.batch(dict.fromkeys(paths))
    assert list(answers) == [LEVEL]
    assert answers[LEVEL].readings is not None
    assert [reading.value for reading in answers[LEVEL].readings] == [1.0, 1.5]

    # Asked again with its ETag, the copy held is still the newest
    again = await client.batch({LEVEL: answers[LEVEL].etag})
    assert again[LEVEL].readings is None


async def test_levels_days_and_the_limit(hass: HomeAssistant, service: FakeService) -> None:
    station = "/v2/sources/ea/stations/3400TH"
    service.know(f"{station}/levels", {"watch": 1, "serious": 3.5})
    service.know(f"{station}/days", {"readings": [[0, 2.5]]})
    client = ServiceClient(hass)
    assert await client.levels("ea", "3400TH") == {"watch": 1.0, "serious": 3.5}
    assert await client.days("ea", "3400TH") == [Reading(datetime.fromtimestamp(0, UTC), 2.5)]
    assert await client.max_stations() == 10


async def test_answers_that_cannot_be_used(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    client = ServiceClient(hass)
    aioclient_mock.get(LIMITS_URL, json={})
    with pytest.raises(WaterlevelError, match="another form"):
        await client.max_stations()
    aioclient_mock.clear_requests()
    aioclient_mock.get(LIMITS_URL, json=[])
    with pytest.raises(WaterlevelError, match="another form"):
        await client.max_stations()
    aioclient_mock.clear_requests()
    aioclient_mock.get(LIMITS_URL, status=404)
    with pytest.raises(StationNotFound):
        await client.max_stations()
    aioclient_mock.clear_requests()
    aioclient_mock.get(LIMITS_URL, exc=aiohttp.ClientError("down"))
    with pytest.raises(WaterlevelError, match="Error fetching"):
        await client.max_stations()


def test_readings_in_another_form() -> None:
    with pytest.raises(WaterlevelError):
        parse_readings({"readings": [["a", "b"]]})


def test_paths_are_asked_for_twenty_at_a_time() -> None:
    assert [len(batch) for batch in in_batches(str(at) for at in range(45))] == [20, 20, 5]


def test_the_service_is_asked_over_https() -> None:
    assert all(url.startswith("https://") for url in (PASS_URL, LIMITS_URL, BATCH_URL))
