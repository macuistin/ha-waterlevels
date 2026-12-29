"""The newest readings of every station the service reads, asked for together.

Each station has a coordinator of its own, but a home makes one request for all of them: the first
station that finds its readings due asks for everything that is.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from dataclasses import dataclass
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
# How soon a series that could not be read is asked for again, twice as long after each failure
RETRY = timedelta(minutes=15)


@dataclass
class _Held:
    """One series: how often it is wanted, when it was last asked for and how often in vain."""

    every: timedelta
    asked: datetime | None = None
    failures: int = 0

    @property
    def wait(self) -> timedelta:
        """How long until it is asked for again: sooner than usual after a failure."""
        if not self.failures:
            return self.every
        # The exponent is held low, as a long outage would overflow a timedelta
        return min(self.every, RETRY * 2 ** min(self.failures - 1, 10))


class SharedReadings:
    """The series every station of the entry wants, kept until they are due again."""

    def __init__(self, client: ServiceClient) -> None:
        self._client = client
        self._held: dict[Series, _Held] = {}
        self._lock = asyncio.Lock()
        # How many of the stations the service always reads, or None while it does not say.
        # Every station is asked for then
        self.always_read: int | None = None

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
        copy = self._client.copies.get(series)
        return copy.readings if copy else []

    def next_try(self, series: Series) -> timedelta:
        """How long a wanted series is good for, or how soon it is tried again after a failure."""
        return self._held[series].wait

    def _past_the_limit(self) -> set[tuple[str, str]]:
        """The stations after the number the service always reads: those added last."""
        if self.always_read is None:
            return set()
        stations = dict.fromkeys((series.country, series.station) for series in self._held)
        return set(list(stations)[self.always_read :])

    def _is_due(self, series: Series, past_the_limit: set[tuple[str, str]]) -> bool:
        held = self._held[series]
        # A copy from before a reload counts, so adding a station reads only the new one
        copy = self._client.copies.get(series)
        came, every = copy.came if copy else None, held.wait
        if (series.country, series.station) in past_the_limit:
            # Any reading of the station counts, so adding it takes no larger request
            came = self._station_came(series)
            every = max(every, PAST_THE_LIMIT_EVERY)
        last = max(filter(None, (held.asked, came)), default=None)
        return last is None or dt_util.utcnow() - last >= every - SLACK

    def _station_came(self, series: Series) -> datetime | None:
        """When anything of the same station last came."""
        station = (series.country, series.station)
        copies = self._client.copies.items()
        came = (copy.came for each, copy in copies if (each.country, each.station) == station)
        return max(came, default=None)

    async def _read(self, wanted: list[Series]) -> None:
        now = dt_util.utcnow()
        for series in wanted:
            # Noted before asking, so a series that fails isn't asked for by every station
            self._held[series].asked = now
        answered = await self._ask(wanted)
        for series in wanted:
            held = self._held[series]
            held.failures = 0 if series in answered else held.failures + 1

    async def _ask(self, wanted: list[Series]) -> set[Series]:
        """Ask for the series, and again for what was put off. Returns those the service answered.

        One of a station past the limit counts as answered: asking sooner would not help.
        """
        answered: set[Series] = set()
        for _ in range(MAX_ROUNDS):
            try:
                newest = await self._client.newest(wanted)
            except WaterlevelError as err:
                _LOGGER.debug("The service could not be read: %s", err)
                return answered
            answered.update(newest.readings, newest.refused)
            wanted = newest.put_off
            if not wanted:
                return answered
        _LOGGER.debug("The service had no time for %s", wanted)
        return answered
