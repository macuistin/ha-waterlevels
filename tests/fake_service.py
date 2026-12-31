"""A pretend Water Levels service, for the tests of what is read through it."""

from __future__ import annotations

from datetime import datetime, timedelta
from http import HTTPStatus
from typing import Any

from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
    AiohttpClientMockResponse,
)
from yarl import URL

from custom_components.water_levels.service_api import (
    ACCOUNT_KEY_HEADER,
    HOME_ASSISTANT_URL,
    LIMITS_URL,
    LINK_URL,
    OVERFLOWS_URL,
    PASS_URL,
    READINGS_URL,
    WARNINGS_URL,
)

NOW = datetime.fromisoformat("2026-10-19T18:15:00+00:00")
PASS_DAYS = 30
# What Home Assistant's own addresses add to those the documents are known by here
HOME_ASSISTANT_PATH = "/home-assistant"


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
        self.says_its_limits = True
        self.max_stations = 10
        self.max_stations_while_changing = 20
        self.max_stations_kept = 40
        # The larger questions left today: past them, only the usual number is answered
        self.changing_hours_left = 2
        self._hour: datetime | None = None
        self._read_in_hour: set[str] = set()
        # Series the service has no time for, each once
        self.puts_off: set[str] = set()
        self.always_puts_off = False
        # What the account host says instead of giving a pass
        self.pass_refusal: AiohttpClientMockResponse | None = None
        self.passes = 0
        self.known_passes: set[str] = set()
        self.expires = datetime.fromisoformat("2026-10-19T18:30:00+00:00") + timedelta(
            days=PASS_DAYS
        )
        # Each question for readings as it was sent, and as the paths of its series
        self.questions: list[dict[str, Any]] = []
        self.rounds: list[list[str]] = []
        self.pass_headers: list[str | None] = []
        # What the service says of each station's official warnings, by its id. None is not known
        self.warnings: dict[str, list[dict[str, Any]] | None] = {}
        # Stations left for want of time, each once
        self.puts_off_warnings: set[str] = set()
        self.reads_warnings = True
        self.forgets_a_station = False
        self.warning_questions: list[dict[str, Any]] = []
        self._mocker = mocker
        self._know_no_overflows()
        self._know_an_account()
        mocker.post(PASS_URL, side_effect=self._pass)
        mocker.get(LIMITS_URL, side_effect=self._limits)
        mocker.post(READINGS_URL, side_effect=self._readings)
        mocker.post(WARNINGS_URL, side_effect=self._warnings)

    def _know_an_account(self) -> None:
        # The account: the code its app shows, what a linked home has and what it follows
        self.link_code = "ABCD2345"
        self.is_linked = False
        # The key a linked home was given, and what it showed with each request to the link
        self.account_key = "wl_tagtagta.secret"
        self.shown_keys: list[str | None] = []
        self.linked_stations = 50
        self.followed: list[tuple[str, str]] = []
        # What the link's address answers with instead, when a test sets one
        self.link_status: int | None = None
        for method in (self._mocker.get, self._mocker.post, self._mocker.delete):
            method(LINK_URL, side_effect=self._link)

    def _know_no_overflows(self) -> None:
        # What the service says of the overflows beside each station, by its id. None is not known
        self.overflows: dict[str, dict[str, Any] | None] = {}
        self.puts_off_overflows: set[str] = set()
        self.reads_overflows = True
        self.overflow_questions: list[dict[str, Any]] = []
        self._mocker.post(OVERFLOWS_URL, side_effect=self._overflows)

    def stations(self, code: str, *stations: dict[str, Any]) -> None:
        self.know(f"/v2/sources/{code}/stations", {"stations": list(stations)})

    def series(self, code: str, station: str, sensor: str, *values: float, **when: Any) -> None:
        path = f"/v2/sources/{code}/stations/{station}/series?sensor={sensor}"
        self.know(path, {"readings": readings(*values, **when)})

    def know(self, path: str, document: Any) -> None:
        """Answer a path with a document, on its own and among a home's readings."""
        if path not in self.documents:
            own_path = path.removeprefix("/v2")
            self._mocker.get(f"{HOME_ASSISTANT_URL}{own_path}", side_effect=self._document)
        self.documents[path] = document

    def asked(self) -> list[str]:
        """Every series asked for so far, as the path of its document."""
        return [path for asked in self.rounds for path in asked]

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

    async def _link(self, method: str, url: URL, data: Any) -> AiohttpClientMockResponse:
        if not self._is_known():
            return AiohttpClientMockResponse(method, url, status=HTTPStatus.UNAUTHORIZED)
        status = self.link_status
        if status is None and method.upper() == "POST":
            status = None if data["code"] == self.link_code else HTTPStatus.NOT_FOUND
        if status is not None:
            return AiohttpClientMockResponse(method, url, status=status)
        if method.upper() != "GET":
            self.is_linked = method.upper() == "POST"
        headers = self._mocker.mock_calls[-1][3] or {}
        self.shown_keys.append(headers.get(ACCOUNT_KEY_HEADER))
        # As the service: only the key opens the account, and it is told once, on linking
        is_told = method.upper() == "POST"
        is_open = self.is_linked and (is_told or self.shown_keys[-1] == self.account_key)
        most = self.linked_stations if is_open else self.max_stations
        followed = self.followed if is_open else []
        answer = {
            "linked": is_open,
            **({"key": self.account_key} if is_told else {}),
            "maxStations": most,
            "maxStationsWhileChanging": most + 10,
            "stations": [{"source": source, "id": number} for source, number in followed],
        }
        return AiohttpClientMockResponse(method, url, json=answer)

    async def _limits(self, method: str, url: URL, data: Any) -> AiohttpClientMockResponse:
        if not self.says_its_limits:
            return AiohttpClientMockResponse(method, url, status=HTTPStatus.BAD_GATEWAY)
        home = {
            "maxStations": self.max_stations,
            "maxStationsWhileChanging": self.max_stations_while_changing,
            "maxStationsKept": self.max_stations_kept,
        }
        limits = {"account": {"homeAssistant": home}}
        return AiohttpClientMockResponse(method, url, json=limits)

    async def _document(self, method: str, url: URL, data: Any) -> AiohttpClientMockResponse:
        if not self._is_known():
            return AiohttpClientMockResponse(method, url, status=HTTPStatus.UNAUTHORIZED)
        path = url.path_qs.replace(HOME_ASSISTANT_PATH, "")
        status = self.statuses.get(path)
        if status is None and path not in self.documents:
            status = HTTPStatus.NOT_FOUND
        if status is not None:
            return AiohttpClientMockResponse(method, url, status=status)
        return AiohttpClientMockResponse(method, url, json=self.documents[path])

    async def _readings(self, method: str, url: URL, data: Any) -> AiohttpClientMockResponse:
        if not self._is_known():
            return AiohttpClientMockResponse(method, url, status=HTTPStatus.UNAUTHORIZED)
        self.questions.append(data)
        self.rounds.append([])
        put_off = len(self.puts_off)
        stations = [
            self._station(station) if self._may_read(station["id"], data["keeps"]) else None
            for station in data["stations"]
        ]
        again = self.always_puts_off or len(self.puts_off) < put_off
        answer = {"stations": stations, "askAgain": again}
        return AiohttpClientMockResponse(method, url, json=answer)

    async def _warnings(self, method: str, url: URL, data: Any) -> AiohttpClientMockResponse:
        if not self.reads_warnings:
            return AiohttpClientMockResponse(method, url, status=HTTPStatus.BAD_GATEWAY)
        self.warning_questions.append(data)
        put_off = self.puts_off_warnings & {station["id"] for station in data["stations"]}
        self.puts_off_warnings -= put_off
        stations = [
            None
            if station["id"] not in self.warnings
            else {
                "isKnown": station["id"] not in put_off
                and self.warnings[station["id"]] is not None,
                "warnings": self.warnings[station["id"]] or [],
            }
            for station in data["stations"]
        ]
        if self.forgets_a_station:
            stations.pop()
        answer = {"stations": stations, "askAgain": bool(put_off)}
        return AiohttpClientMockResponse(method, url, json=answer)

    async def _overflows(self, method: str, url: URL, data: Any) -> AiohttpClientMockResponse:
        if not self.reads_overflows:
            return AiohttpClientMockResponse(method, url, status=HTTPStatus.BAD_GATEWAY)
        self.overflow_questions.append(data)
        put_off = self.puts_off_overflows & {station["id"] for station in data["stations"]}
        self.puts_off_overflows -= put_off
        stations = [
            None if station["id"] in put_off else self.overflows.get(station["id"])
            for station in data["stations"]
        ]
        answer = {"stations": stations, "askAgain": bool(put_off)}
        return AiohttpClientMockResponse(method, url, json=answer)

    def _may_read(self, station: str, kept: int) -> bool:
        """Whether a station is read, counting the different ones in an hour as the service does."""
        hour = dt_util.utcnow().replace(minute=0, second=0, microsecond=0)
        if hour != self._hour:
            self._hour, self._read_in_hour = hour, set()
        if station in self._read_in_hour:
            return True
        always = max(self.max_stations, min(kept, self.max_stations_kept))
        room_for_changes = self.max_stations_while_changing - self.max_stations
        count = len(self._read_in_hour)
        if count == always and self.changing_hours_left:
            self.changing_hours_left -= 1
        elif count == always or count == always + room_for_changes:
            return False
        self._read_in_hour.add(station)
        return True

    def _station(self, station: dict[str, Any]) -> dict[str, Any]:
        path = f"/v2/sources/{station['source']}/stations/{station['id']}/series?sensor="
        return {
            span: self._series_of([(sensor, f"{path}{sensor}{suffix}") for sensor in station[span]])
            for span, suffix in (("sensors", ""), ("week", "&span=week"))
            if span in station
        }

    def _series_of(self, asked: list[tuple[str, str]]) -> dict[str, Any]:
        self.rounds[-1] += [path for _, path in asked]
        answered = {}
        for sensor, path in asked:
            if path in self.puts_off:
                self.puts_off.remove(path)
            elif path in self.documents and path not in self.statuses:
                answered[sensor] = self.documents[path]
        return answered


@pytest.fixture
def service(aioclient_mock: AiohttpClientMocker) -> FakeService:
    """The service, answering every Home Assistant that asks for a pass."""
    return FakeService(aioclient_mock)
