"""The Water Levels service: every request to it, and all parsing of its answers.

The service reads each publisher once for everybody and gives the readings in one form: metres,
m³/s and °C, with times in UTC. Each Home Assistant asks it for a pass of its own, which needs no
account and says nothing about who asks.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from http import HTTPStatus
import logging
from typing import Any

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .api import Reading, StationNotFound, WaterlevelError
from .const import DOMAIN, SERVICE_ACCOUNT_URL, SERVICE_READINGS_URL
from .past_floods import PastFloods

_LOGGER = logging.getLogger(__name__)
TIMEOUT = aiohttp.ClientTimeout(total=30)
# These ask about all of a home's stations at once, and wait for the slowest publisher
WHOLE_HOME_TIMEOUT = aiohttp.ClientTimeout(total=60)
PASS_URL = f"{SERVICE_ACCOUNT_URL}/v2/auth/home-assistant-pass"
LIMITS_URL = f"{SERVICE_ACCOUNT_URL}/v2/config"
LINK_URL = f"{SERVICE_ACCOUNT_URL}/v2/auth/home-assistant-link"
# Home Assistant has addresses of its own on the service, apart from those of the phone app
HOME_ASSISTANT_URL = f"{SERVICE_READINGS_URL}/v2/home-assistant"
READINGS_URL = f"{HOME_ASSISTANT_URL}/readings"
WARNINGS_URL = f"{HOME_ASSISTANT_URL}/warnings"
OVERFLOWS_URL = f"{HOME_ASSISTANT_URL}/overflows"
# Those that ask about every station of a home at once
WHOLE_HOME_URLS = (READINGS_URL, WARNINGS_URL, OVERFLOWS_URL)
# A pass is good for 30 days, and is renewed well before it ends
RENEW_BEFORE = timedelta(days=10)
# Among a station's details: the day a long quiet gauge last reported. It is true only while it is
QUIET_SINCE = "quiet_since"
# After the service gave no pass, nothing asks for one again for this long. Every station of a
# home asks at start, and each would otherwise wait for the service in turn.
PASS_RETRY = timedelta(minutes=1)
STORAGE_VERSION = 1
STORAGE_KEY = f"{DOMAIN}.service_pass"
DATA_CLIENT = f"{DOMAIN}_service_client"
# How long a country's list of stations is good for: the setup steps ask for it several times
STATIONS_TTL = timedelta(hours=1)
# Adding or removing a station loads the entry again, which needs no new look at the limits
LIMITS_TTL = timedelta(hours=1)
# The service's word for "no more homes for now"
INSTALLATIONS_FULL = "installations_full"


class ServiceFull(WaterlevelError):
    """The service takes no more Home Assistants for now."""


class LinkRefused(WaterlevelError):
    """The service doesn't link this home. `reason` is the key of the message the step shows."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


# The header a linked home shows its account key in, with its pass
ACCOUNT_KEY_HEADER = "x-water-levels-account-key"

# Why the link's address refuses, by the status it answers with
LINK_REFUSALS = {
    HTTPStatus.NOT_FOUND: "code_not_known",
    HTTPStatus.CONFLICT: "account_full",
    HTTPStatus.TOO_MANY_REQUESTS: "too_many_tries",
}


@dataclass(frozen=True)
class AccountLink:
    """What the service says of the account this home is linked to."""

    is_linked: bool
    usual: int
    while_changing: int
    # Each station the account follows, as the service's code of its country and its number
    followed: tuple[tuple[str, str], ...]
    # Told only by the answer that links
    key: str | None = None


@dataclass(frozen=True)
class ServicePass:
    """What this Home Assistant shows the service, and when it stops being good."""

    token: str
    expires: datetime


class Span(StrEnum):
    """How much of a series is asked for, by the service's name of it."""

    DAY = "sensors"
    WEEK = "week"


@dataclass(frozen=True)
class Series:
    """The readings of one sensor of one station, all by the service's names."""

    country: str
    station: str
    sensor: str
    span: Span = Span.DAY


@dataclass(frozen=True)
class Copy:
    """The newest readings of a series, and when they came."""

    readings: list[Reading]
    came: datetime


@dataclass(frozen=True)
class NewestReadings:
    """What one request brought. A series that isn't there could not be read this time."""

    readings: dict[Series, list[Reading]]
    # What the service had no time for, and is worth asking for at once
    put_off: list[Series]
    # Those of a station past the number a home may read in an hour
    refused: list[Series]


@dataclass(frozen=True)
class PlaceInService:
    """A station as the service knows it, and where it stands."""

    country: str
    station: str
    latitude: float
    longitude: float


@dataclass(frozen=True)
class HomeAnswer:
    """What the service says of the official warnings of each station asked about."""

    stations: list[Any]
    # Whether some were left for want of time, and are worth asking for at once
    is_unfinished: bool


@dataclass(frozen=True)
class StationLimits:
    """How many different stations the service reads for one home in an hour."""

    usual: int
    # In a few hours of a day, so that someone can replace all their stations
    while_changing: int
    # The most a home keeps that had more before there was a limit
    kept: int


def parse_readings(document: Any) -> list[Reading]:
    """`{"readings": [[seconds, value], ...]}` as readings, oldest first."""
    try:
        return [
            Reading(datetime.fromtimestamp(seconds, UTC), float(value))
            for seconds, value in document["readings"]
        ]
    except (KeyError, TypeError, ValueError) as err:
        raise WaterlevelError(f"The service's readings have another form: {err}") from err


def _entries(document: Mapping[str, Any], name: str) -> list[dict[str, Any]]:
    """A list the service gives under a name, without what can't be one of its entries."""
    entries = document.get(name, [])
    if not isinstance(entries, list):
        raise WaterlevelError(f"The service's {name} have another form")
    return [entry for entry in entries if isinstance(entry, dict)]


def _is_station(entry: dict[str, Any]) -> bool:
    """Whether a listed station has all that is needed to show and read it."""
    return (
        all(isinstance(entry.get(name), str) for name in ("id", "name"))
        and all(isinstance(entry.get(name), int | float) for name in ("lat", "lon"))
        and isinstance(entry.get("sensors"), list)
        and isinstance(entry.get("alsoMeasured", []), list)
    )


def _parse_numbers(named: Any) -> dict[str, float]:
    """Numbers by name, as the service gives a station's levels and its flows."""
    try:
        return {str(name): float(value) for name, value in named.items()}
    except (AttributeError, TypeError, ValueError) as err:
        raise WaterlevelError(f"The service's figures have another form: {err}") from err


def _questions(wanted: Iterable[Series]) -> list[dict[str, Any]]:
    """Each station once, in the order given, with the sensors wanted of it."""
    stations: dict[tuple[str, str], dict[str, Any]] = {}
    for series in wanted:
        blank = {"source": series.country, "id": series.station}
        station = stations.setdefault((series.country, series.station), blank)
        station.setdefault(series.span.value, []).append(series.sensor)
    return list(stations.values())


def _parse_newest(wanted: list[Series], document: dict[str, Any]) -> NewestReadings:
    """The answer for each series, by the station's place in the question."""
    answered = document.get("stations")
    asked = list(dict.fromkeys((series.country, series.station) for series in wanted))
    if not isinstance(answered, list) or len(answered) != len(asked):
        raise WaterlevelError("The service's readings have another form")
    stations = dict(zip(asked, answered, strict=True))
    readings: dict[Series, list[Reading]] = {}
    missing: list[Series] = []
    refused: list[Series] = []
    for series in wanted:
        if (station := stations[series.country, series.station]) is None:
            refused.append(series)
            continue
        if (given := _answer_for(series, station)) is None:
            missing.append(series)
            continue
        try:
            readings[series] = parse_readings(given)
        except WaterlevelError as err:
            _LOGGER.debug("The answer for %s can't be read: %s", series, err)
    return NewestReadings(readings, missing if document.get("askAgain") else [], refused)


def _parse_limits(document: dict[str, Any]) -> StationLimits:
    """The part of the service's settings that is about a home's stations."""
    try:
        home = document["account"]["homeAssistant"]
        return StationLimits(
            int(home["maxStations"]),
            int(home["maxStationsWhileChanging"]),
            int(home["maxStationsKept"]),
        )
    except (KeyError, TypeError, ValueError) as err:
        raise WaterlevelError(f"The service's limits have another form: {err}") from err


def _parse_link(document: dict[str, Any]) -> AccountLink:
    try:
        return AccountLink(
            document["linked"] is True,
            int(document["maxStations"]),
            int(document["maxStationsWhileChanging"]),
            tuple((str(each["source"]), str(each["id"])) for each in document["stations"]),
            str(document["key"]) if document.get("key") else None,
        )
    except (KeyError, TypeError, ValueError) as err:
        raise WaterlevelError(f"The service's account link has another form: {err!r}") from err


def _answer_for(series: Series, station: Any) -> Any:
    """What the service gave for one series of a station, None where it gave nothing."""
    span = station.get(series.span.value) if isinstance(station, dict) else None
    return span.get(series.sensor) if isinstance(span, dict) else None


class ServiceClient:
    """Reads the service with the pass this Home Assistant was given. There is only one client."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._session = async_get_clientsession(hass)
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY, private=True)
        self._pass: ServicePass | None = None
        self._pass_lock = asyncio.Lock()
        self._pass_failure: tuple[datetime, WaterlevelError] | None = None
        # Whether the service last refused this home because it takes no more of them
        self.is_full = False
        self._limits: tuple[datetime, StationLimits] | None = None
        self._stations: dict[str, tuple[datetime, list[dict[str, Any]]]] = {}
        # Kept here as the client outlives a reload of the entry, which adding a station causes
        self.copies: dict[Series, Copy] = {}
        # How many stations this home had before there was a limit. The service allows it as many
        self.kept_stations = 0
        # The linked account's key. The entry keeps it, and tells it here before anything is read
        self.account_key: str | None = None

    async def stations(self, country: str) -> list[dict[str, Any]]:
        """Every station of a country, as `docs/api.md` of the service gives them."""
        now = dt_util.utcnow()
        held = self._stations.get(country)
        if held is not None and now - held[0] < STATIONS_TTL:
            return held[1]
        document = await self._get(f"/sources/{country}/stations")
        # One odd station must not take the country's others with it
        stations = [entry for entry in _entries(document, "stations") if _is_station(entry)]
        self._stations[country] = (now, stations)
        return stations

    async def described(self) -> dict[str, Any]:
        """What the service says of every country it reads."""
        document = await self._get("/sources")
        return {"sources": _entries(document, "sources")}

    async def coverage(self) -> dict[str, Any]:
        """The outline of what each country's stations cover."""
        document = await self._get("/coverage")
        return {"areas": _entries(document, "areas")}

    async def series(self, path: str) -> list[Reading]:
        """The readings at one address of a station."""
        return parse_readings(await self._get(path))

    async def levels(self, country: str, station: str) -> dict[str, float]:
        """The watch, alert and serious levels of a station, each only where there is one."""
        levels = await self._get(f"/sources/{country}/stations/{station}/levels")
        return _parse_numbers(levels)

    async def details(self, country: str, station: str) -> dict[str, str | float]:
        """What the publisher says of the station itself, by the names we show it under."""
        document = await self._get(f"/sources/{country}/stations/{station}/details")
        details = document.get("details")
        if not isinstance(details, dict):
            raise WaterlevelError("The service's details have another form")
        return {
            name: value
            for name, value in details.items()
            if isinstance(value, str | int | float) and not isinstance(value, bool)
        }

    async def past_floods(self, country: str, station: str) -> dict[str, Any]:
        """The floods the station has recorded, in the form `PastFloods` reads."""
        document = await self._get(f"/sources/{country}/stations/{station}/floods")
        try:
            PastFloods.from_document(document)
        except (AttributeError, KeyError, TypeError, ValueError) as err:
            raise WaterlevelError(f"The service's floods have another form: {err!r}") from err
        return document

    async def flow_percentiles(self, country: str, station: str) -> dict[str, float]:
        """The flow exceeded each percent of the time ({"p05": m³/s, ...}), or {} with none."""
        record = await self._get(f"/sources/{country}/stations/{station}/record")
        exceeded = _parse_numbers(record.get("flowExceeded") or {})
        try:
            return {f"p{int(percent):02d}": flow for percent, flow in exceeded.items()}
        except ValueError as err:
            raise WaterlevelError(f"The service's figures have another form: {err}") from err

    async def days(self, country: str, station: str) -> list[Reading]:
        """A level for each day of the last ten years."""
        return await self.series(f"/sources/{country}/stations/{station}/days")

    async def past_month(self, country: str, station: str, sensor: str) -> list[Reading]:
        """A reading for each hour of the last month."""
        path = f"/sources/{country}/stations/{station}/series"
        return await self.series(f"{path}?sensor={sensor}&span=month")

    async def station_limits(self) -> StationLimits:
        """How many stations the service reads for one home."""
        now = dt_util.utcnow()
        if self._limits is not None and now - self._limits[0] < LIMITS_TTL:
            return self._limits[1]
        limits = _parse_limits(await self._request("GET", LIMITS_URL, {}))
        self._limits = (now, limits)
        return limits

    async def account_link(self) -> AccountLink:
        """What this home has of the account it is linked to, if it is."""
        return _parse_link(await self._with_pass("GET", LINK_URL, None))

    async def link_account(self, code: str) -> AccountLink:
        """Link this home to the account that showed the code. Raises LinkRefused."""
        link = _parse_link(await self._with_pass("POST", LINK_URL, {"code": code}))
        if link.is_linked and link.key is None:
            raise WaterlevelError("The service linked this home and gave it no key")
        self.account_key = link.key
        return link

    async def unlink_account(self) -> None:
        await self._with_pass("DELETE", LINK_URL, None)
        self.account_key = None

    async def newest(self, wanted: list[Series]) -> NewestReadings:
        """The newest readings of every series, whatever its station, in one request."""
        question = {"stations": _questions(wanted), "keeps": self.kept_stations}
        document = await self._with_pass("POST", READINGS_URL, question)
        newest = _parse_newest(wanted, document)
        now = dt_util.utcnow()
        self.copies |= {each: Copy(readings, now) for each, readings in newest.readings.items()}
        self._let_go_of_old_lists(now)
        return newest

    async def official_warnings(self, places: list[PlaceInService], language: str) -> HomeAnswer:
        """The official warnings that reach each station, in `language` or translated into it."""
        question = {
            "stations": [
                {
                    "source": place.country,
                    "id": place.station,
                    "lat": place.latitude,
                    "lon": place.longitude,
                }
                for place in places
            ],
            "language": language,
            "translates": True,
        }
        document = await self._with_pass("POST", WARNINGS_URL, question)
        stations = document.get("stations")
        if not isinstance(stations, list) or len(stations) != len(places):
            raise WaterlevelError("The service's warnings have another form")
        return HomeAnswer(stations, document.get("askAgain") is True)

    async def overflows(self, places: list[PlaceInService]) -> HomeAnswer:
        """The sewer overflows beside each station."""
        question = {
            "stations": [{"source": place.country, "id": place.station} for place in places]
        }
        document = await self._with_pass("POST", OVERFLOWS_URL, question)
        stations = document.get("stations")
        if not isinstance(stations, list) or len(stations) != len(places):
            raise WaterlevelError("The service's overflows have another form")
        return HomeAnswer(stations, document.get("askAgain") is True)

    def _let_go_of_old_lists(self, now: datetime) -> None:
        """Free the lists of stations a search or a start needed: they are megabytes."""
        self._stations = {
            country: held
            for country, held in self._stations.items()
            if now - held[0] < STATIONS_TTL
        }

    async def async_forget_pass(self) -> None:
        """Forget the pass, once Home Assistant has no station left."""
        self._pass = None
        self.account_key = None
        self.is_full = False
        self.copies.clear()
        await self._store.async_remove()

    async def _get(self, path: str) -> dict[str, Any]:
        return await self._with_pass("GET", f"{HOME_ASSISTANT_URL}{path}", None)

    async def _with_pass(self, method: str, url: str, body: Any) -> dict[str, Any]:
        """Ask with the pass, and once more with a new one if the service no longer knows it."""
        used = await self._current_pass()
        try:
            return await self._request(method, url, self._authorised(used), body)
        except _PassRefused:
            _LOGGER.debug("The service no longer knows the pass, so a new one is asked for")
        renewed = await self._replace_pass(used)
        return await self._request(method, url, self._authorised(renewed), body)

    def _authorised(self, held: ServicePass) -> dict[str, str]:
        """The pass, and the account's key for a linked home."""
        headers = _pass_header(held)
        if self.account_key:
            headers[ACCOUNT_KEY_HEADER] = self.account_key
        return headers

    async def _current_pass(self) -> ServicePass:
        """The pass held, renewed when it ends soon, or a first one."""
        async with self._pass_lock:
            if self._pass is None:
                self._pass = await self._stored_pass()
            held = self._pass
            if held is None:
                return await self._new_pass({})
            if held.expires - dt_util.utcnow() > RENEW_BEFORE:
                return held
            try:
                return await self._new_pass(_pass_header(held))
            except _PassRefused:
                return await self._new_pass({})
            except WaterlevelError:
                # There are days left to renew it in
                if held.expires > dt_util.utcnow():
                    return held
                raise

    async def _replace_pass(self, refused: ServicePass) -> ServicePass:
        """A new pass, unless another request has just replaced the refused one."""
        async with self._pass_lock:
            if self._pass is not None and self._pass != refused:
                return self._pass
            return await self._new_pass({})

    async def _stored_pass(self) -> ServicePass | None:
        stored = await self._store.async_load()
        return _parse_pass(stored) if stored else None

    async def _new_pass(self, headers: dict[str, str]) -> ServicePass:
        now = dt_util.utcnow()
        if self._pass_failure is not None and now - self._pass_failure[0] < PASS_RETRY:
            raise self._pass_failure[1]
        try:
            given = await self._request("POST", PASS_URL, headers)
        except _PassRefused:
            raise
        except WaterlevelError as err:
            self._pass_failure = (now, err)
            self.is_full = isinstance(err, ServiceFull)
            raise
        new = _parse_pass(given)
        if new is None:
            raise WaterlevelError("The service's pass has another form")
        self._pass = new
        self.is_full = False
        await self._store.async_save({"pass": given["pass"], "expiresAt": given["expiresAt"]})
        return new

    async def _request(
        self, method: str, url: str, headers: dict[str, str], body: Any = None
    ) -> dict[str, Any]:
        """One request. Home Assistant's own session names itself, as the service asks."""
        timeout = WHOLE_HOME_TIMEOUT if url in WHOLE_HOME_URLS else TIMEOUT
        try:
            async with self._session.request(
                method, url, headers=headers, json=body, timeout=timeout
            ) as answer:
                if answer.status == HTTPStatus.UNAUTHORIZED:
                    raise _PassRefused(f"The pass was refused by {url}")
                if url == LINK_URL and (reason := LINK_REFUSALS.get(HTTPStatus(answer.status))):
                    raise LinkRefused(reason)
                if answer.status == HTTPStatus.NOT_FOUND:
                    raise StationNotFound(f"Not found: {url}")
                if answer.status == HTTPStatus.FORBIDDEN:
                    raise _refusal(await answer.text())
                answer.raise_for_status()
                document = await answer.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise WaterlevelError(f"Error fetching {url}: {err}") from err
        if not isinstance(document, dict):
            raise WaterlevelError(f"The answer of {url} has another form")
        return document


class _PassRefused(WaterlevelError):
    """The service doesn't know the pass, or it has ended."""


def _pass_header(held: ServicePass) -> dict[str, str]:
    """The pass alone, which is all that renewing it takes."""
    return {"Authorization": f"Bearer {held.token}"}


def _refusal(body: str) -> WaterlevelError:
    """Why the service refuses this home."""
    if INSTALLATIONS_FULL in body:
        return ServiceFull("The service takes no more homes for now")
    return WaterlevelError("The service refused the request")


def _parse_pass(given: dict[str, Any]) -> ServicePass | None:
    """A pass as the service gives it and as it is stored, or None in another form."""
    try:
        return ServicePass(given["pass"], datetime.fromtimestamp(given["expiresAt"], UTC))
    except (KeyError, TypeError, ValueError):
        return None


def async_get_service(hass: HomeAssistant) -> ServiceClient:
    """The one client of the service, made on first use.

    The setup steps use it before there is an entry, so it lives in hass.data.
    """
    client: ServiceClient | None = hass.data.get(DATA_CLIENT)
    if client is None:
        client = hass.data[DATA_CLIENT] = ServiceClient(hass)
    return client
