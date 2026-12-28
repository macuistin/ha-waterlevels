"""The newest readings of every station the service reads, asked for together.

Each station has a coordinator of its own, but a home makes one request for all of them: the first
station that finds its readings due asks for everything that is.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging

from homeassistant.util import dt as dt_util

from .api import Reading, WaterlevelError
from .service_api import Series, ServiceClient

_LOGGER = logging.getLogger(__name__)
# Coordinators don't wake at the same second, so a copy this close to due counts as due
SLACK = timedelta(minutes=2)
# How often the service is asked again at once for what it had no time for
MAX_ROUNDS = 3
# The service gives a station past the usual number only a few times a day
PAST_THE_LIMIT_EVERY = timedelta(hours=12)


@dataclass
class _Held:
    """One series: how often it is wanted, and the copy held."""

    every: timedelta
    readings: list[Reading] = field(default_factory=list)
    asked: datetime | None = None


@dataclass(frozen=True)
class HomeAllowance:
    """How many of a home's stations the service always reads, and how many it had before.

    `stations` is None while the service doesn't say, and then every station is asked for.
    """

    stations: int | None
    kept: int


class SharedReadings:
    """The series every station of the entry wants, kept until they are due again."""

    def __init__(self, client: ServiceClient) -> None:
        self._client = client
        self._held: dict[Series, _Held] = {}
        self._lock = asyncio.Lock()
        self.allowance = HomeAllowance(None, 0)

    def want(self, wanted: Iterable[Series], every: timedelta) -> None:
        """Ask for these series from now on, each no more often than `every`."""
        for series in wanted:
            self._held[series] = _Held(every)

    async def newest(self, series: Series) -> list[Reading]:
        """The readings of a wanted series, oldest first. Empty when nothing was ever read."""
        async with self._lock:
            past = self._past_the_limit()
            if self._is_due(series, past):
                await self._read([wanted for wanted in self._held if self._is_due(wanted, past)])
        return self._held[series].readings

    def _past_the_limit(self) -> set[tuple[str, str]]:
        """The stations after the number the service always reads: those added last."""
        if self.allowance.stations is None:
            return set()
        stations = dict.fromkeys((series.country, series.station) for series in self._held)
        return set(list(stations)[self.allowance.stations :])

    def _is_due(self, series: Series, past_the_limit: set[tuple[str, str]]) -> bool:
        held = self._held[series]
        if held.asked is None:
            return True
        every = held.every
        if (series.country, series.station) in past_the_limit:
            every = max(every, PAST_THE_LIMIT_EVERY)
        return dt_util.utcnow() - held.asked >= every - SLACK

    async def _read(self, wanted: list[Series]) -> None:
        now = dt_util.utcnow()
        for series in wanted:
            # Noted before asking, so a series that fails isn't asked for by every station
            self._held[series].asked = now
        for _ in range(MAX_ROUNDS):
            try:
                newest = await self._client.newest(wanted, self.allowance.kept)
            except WaterlevelError as err:
                _LOGGER.debug("The service could not be read: %s", err)
                return
            for series, readings in newest.readings.items():
                self._held[series].readings = readings
            wanted = newest.put_off
            if not wanted:
                return
        _LOGGER.debug("The service had no time for %s", wanted)
