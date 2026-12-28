"""The newest readings of every station the service reads, asked for together.

Each station has a coordinator of its own, but a home makes one round of requests for all of them:
the first station that finds its readings due asks for everything that is.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging

from homeassistant.util import dt as dt_util

from .api import Reading, WaterlevelError
from .service_api import SeriesAnswer, ServiceClient, in_batches

_LOGGER = logging.getLogger(__name__)
# Coordinators don't wake at the same second, so a copy this close to due counts as due
SLACK = timedelta(minutes=2)
# The service reads only so many publishers in one request and puts the rest off
MAX_ROUNDS = 4
# One home may read this many series a day. The service allows 5,000, and setup and restarts
# need some of them.
SERIES_PER_DAY = 4500


@dataclass
class _Held:
    """One series: how often it is wanted, and the copy held."""

    every: timedelta
    readings: list[Reading] = field(default_factory=list)
    etag: str | None = None
    asked: datetime | None = None


class SharedReadings:
    """The series every station of the entry wants, kept until they are due again."""

    def __init__(self, client: ServiceClient) -> None:
        self._client = client
        self._held: dict[str, _Held] = {}
        self._lock = asyncio.Lock()

    def want(self, paths: Iterable[str], every: timedelta) -> None:
        """Ask for these series from now on, each no more often than `every`."""
        for path in paths:
            self._held[path] = _Held(every)

    async def newest(self, path: str) -> list[Reading]:
        """The last day of a wanted series, oldest first. Empty when nothing was ever read."""
        async with self._lock:
            if self._is_due(path):
                await self._read([wanted for wanted in self._held if self._is_due(wanted)])
        return self._held[path].readings

    def _is_due(self, path: str) -> bool:
        held = self._held[path]
        if held.asked is None:
            return True
        return dt_util.utcnow() - held.asked >= max(held.every, self._shortest_pace()) - SLACK

    def _shortest_pace(self) -> timedelta:
        """How often all the series may be read within the day's allowance."""
        return timedelta(days=1) * len(self._held) / SERIES_PER_DAY

    async def _read(self, paths: list[str]) -> None:
        now = dt_util.utcnow()
        for path in paths:
            # Noted before asking, so a series that fails isn't asked for by every station
            self._held[path].asked = now
        for _ in range(MAX_ROUNDS):
            answered = await self._ask(paths)
            paths = [path for path in paths if path not in answered]
            if not paths or not answered:
                break
        if paths:
            _LOGGER.debug("No answer this time for %s", paths)

    async def _ask(self, paths: list[str]) -> set[str]:
        """Ask for the series, and say which of them were answered."""
        answered: set[str] = set()
        for batch in in_batches(paths):
            try:
                answers = await self._client.batch({path: self._held[path].etag for path in batch})
            except WaterlevelError as err:
                _LOGGER.debug("The service could not be read: %s", err)
                continue
            for path, answer in answers.items():
                self._keep(path, answer)
            answered |= answers.keys()
        return answered

    def _keep(self, path: str, answer: SeriesAnswer) -> None:
        held = self._held[path]
        if answer.readings is not None:
            held.readings = answer.readings
            held.etag = answer.etag
