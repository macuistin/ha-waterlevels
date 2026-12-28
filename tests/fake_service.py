"""A pretend Water Levels service, for the tests of what is read through it."""

from __future__ import annotations

from datetime import datetime, timedelta
from http import HTTPStatus
import json
from typing import Any

import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
    AiohttpClientMockResponse,
)
from yarl import URL

from custom_components.water_levels.service_api import BATCH_URL, LIMITS_URL, PASS_URL

NOW = datetime.fromisoformat("2026-10-19T18:15:00+00:00")
PASS_DAYS = 30


def readings(*values: float, until: datetime = NOW, every: int = 15) -> list[list[float]]:
    """A series as the service gives it, its last value at `until`, one each `every` minutes."""
    first = until - timedelta(minutes=every * (len(values) - 1))
    return [
        [int((first + timedelta(minutes=every * at)).timestamp()), value]
        for at, value in enumerate(values)
    ]


class FakeService:
    """Answers as the service does. A test sets what it knows, and reads what it was asked."""

    def __init__(self, mocker: AiohttpClientMocker) -> None:
        # Each document by its path on the readings host, as `/v2/sources/ea/stations`
        self.documents: dict[str, Any] = {}
        # Paths answered with another status, in a batch and on their own
        self.statuses: dict[str, int] = {}
        self.max_stations = 10
        # What the account host says instead of giving a pass
        self.pass_refusal: AiohttpClientMockResponse | None = None
        self.passes = 0
        self.known_passes: set[str] = set()
        self.expires = datetime.fromisoformat("2026-10-19T18:30:00+00:00") + timedelta(
            days=PASS_DAYS
        )
        self.batches: list[list[dict[str, Any]]] = []
        self.pass_headers: list[str | None] = []
        self._mocker = mocker
        mocker.post(PASS_URL, side_effect=self._pass)
        mocker.get(LIMITS_URL, side_effect=self._limits)
        mocker.post(BATCH_URL, side_effect=self._batch)

    def stations(self, code: str, *stations: dict[str, Any]) -> None:
        self.know(f"/v2/sources/{code}/stations", {"stations": list(stations)})

    def series(self, code: str, station: str, sensor: str, *values: float, **when: Any) -> None:
        path = f"/v2/sources/{code}/stations/{station}/series?sensor={sensor}"
        self.know(path, {"readings": readings(*values, **when)})

    def know(self, path: str, document: Any) -> None:
        """Answer a path with a document, on its own and in a batch."""
        if path not in self.documents:
            self._mocker.get(f"https://api.waterlevels.stream{path}", side_effect=self._document)
        self.documents[path] = document

    def asked(self) -> list[str]:
        """Every path asked for in a batch so far."""
        return [question["path"] for batch in self.batches for question in batch]

    def _last_authorisation(self) -> str | None:
        headers = self._mocker.mock_calls[-1][3] or {}
        return headers.get("Authorization")

    def _is_known(self) -> bool:
        given = self._last_authorisation()
        return given is not None and given.removeprefix("Bearer ") in self.known_passes

    async def _pass(self, method: str, url: URL, data: Any) -> AiohttpClientMockResponse:
        self.pass_headers.append(self._last_authorisation())
        if self.pass_refusal is not None:
            return self.pass_refusal
        if self.pass_headers[-1] is not None and not self._is_known():
            return AiohttpClientMockResponse(method, url, status=HTTPStatus.UNAUTHORIZED)
        self.passes += 1
        token = f"pass-{self.passes}"
        self.known_passes = {token}
        expires = int(self.expires.timestamp())
        return AiohttpClientMockResponse(method, url, json={"pass": token, "expiresAt": expires})

    async def _limits(self, method: str, url: URL, data: Any) -> AiohttpClientMockResponse:
        limits = {"account": {"followedStations": {"maxOnFreePlan": self.max_stations}}}
        return AiohttpClientMockResponse(method, url, json=limits)

    async def _document(self, method: str, url: URL, data: Any) -> AiohttpClientMockResponse:
        if not self._is_known():
            return AiohttpClientMockResponse(method, url, status=HTTPStatus.UNAUTHORIZED)
        path = url.path_qs
        status = self.statuses.get(path)
        if status is None and path not in self.documents:
            status = HTTPStatus.NOT_FOUND
        if status is not None:
            return AiohttpClientMockResponse(method, url, status=status)
        return AiohttpClientMockResponse(method, url, json=self.documents[path])

    async def _batch(self, method: str, url: URL, data: Any) -> AiohttpClientMockResponse:
        if not self._is_known():
            return AiohttpClientMockResponse(method, url, status=HTTPStatus.UNAUTHORIZED)
        self.batches.append(data["requests"])
        results = [self._answer(question) for question in data["requests"]]
        return AiohttpClientMockResponse(method, url, json={"results": results})

    def _answer(self, question: dict[str, Any]) -> dict[str, Any]:
        path = question["path"]
        if status := self.statuses.get(path):
            return {"status": status}
        if path not in self.documents:
            return {"status": HTTPStatus.NOT_FOUND}
        body = json.dumps(self.documents[path])
        etag = f'"{hash(body)}"'
        if question.get("ifNoneMatch") == etag:
            return {"status": HTTPStatus.NOT_MODIFIED, "etag": etag}
        return {"status": HTTPStatus.OK, "etag": etag, "body": body}


@pytest.fixture
def service(aioclient_mock: AiohttpClientMocker) -> FakeService:
    """The service, answering every Home Assistant that asks for a pass."""
    return FakeService(aioclient_mock)
