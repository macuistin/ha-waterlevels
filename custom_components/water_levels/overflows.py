"""The sewer overflows beside each station, as the water companies' monitors tell it.

The service reads the companies and picks the overflows near each station. One request asks about
all the stations of a home. A monitor says that an overflow ran and never how dirty the water is,
and a monitor or a company that tells nothing is never read as "no overflow".
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey

from .api import WaterlevelError
from .const import DOMAIN
from .service_api import async_get_service
from .service_catalogue import async_get_catalogue
from .service_station import ServiceStation

_LOGGER = logging.getLogger(__name__)
OFFER = "overflows"
UPDATE_EVERY = timedelta(minutes=15)
# Without an answer for longer than this nobody knows whether an overflow still runs
KNOWN_FOR = timedelta(hours=1)
# How often the service is asked again at once for what it had no time for
MAX_ROUNDS = 3


@dataclass(frozen=True)
class Overflow:
    """One overflow that runs, or ran lately."""

    company: str
    # The water it runs into, as the company writes it
    water: str | None
    is_running: bool
    # Whether that water is the station's river. No company says whether it is upstream
    is_on_this_river: bool
    kilometres: float
    started: datetime | None
    ended: datetime | None


@dataclass(frozen=True)
class Overflows:
    """What the monitors near a station say."""

    # How many overflows near the station have a monitor
    monitors: int
    running: int
    # Monitors that tell nothing now
    not_known: int
    listed: list[Overflow]
    companies: list[str]
    # Companies that could not be asked
    not_asked: list[str]

    @property
    def is_near_any(self) -> bool:
        return self.monitors > 0

    @property
    def is_running(self) -> bool | None:
        """None where none is told to run but not every monitor answered."""
        if self.running:
            return True
        if self.not_known or self.not_asked or not self.monitors:
            return None
        return False


def parse_overflows(station: Any) -> Overflows | None:
    """What was told of one station, or None when it can't be read, which is not "none"."""
    if not isinstance(station, dict):
        return None
    try:
        return Overflows(
            monitors=int(station["watched"]),
            running=int(station["running"]),
            not_known=int(station["notKnown"]),
            listed=[_parse_overflow(each) for each in station["overflows"]],
            companies=[str(name) for name in station["companies"]],
            not_asked=[str(name) for name in station.get("failed", [])],
        )
    except (KeyError, TypeError, ValueError, OverflowError, OSError) as err:
        _LOGGER.debug("The overflows of the service have another form: %r", err)
        return None


def _parse_overflow(given: dict[str, Any]) -> Overflow:
    water = given.get("water")
    return Overflow(
        company=str(given["company"]),
        water=None if water is None else str(water),
        is_running=given["isRunning"] is True,
        is_on_this_river=given["isOnThisRiver"] is True,
        kilometres=float(given["kilometres"]),
        started=_moment(given.get("startedAt")),
        ended=_moment(given.get("endedAt")),
    )


def _moment(seconds: float | None) -> datetime | None:
    return None if seconds is None else datetime.fromtimestamp(seconds, UTC)


@dataclass(frozen=True)
class Checked:
    """What the service said of one station, and when."""

    overflows: Overflows
    when: datetime


# Kept apart from the entry, as adding a station loads that again
DATA_CHECKED: HassKey[dict[str, Checked]] = HassKey(f"{DOMAIN}_overflows")


class SewerOverflows(DataUpdateCoordinator[None]):
    """Asks about every station of the entry at once, and again every quarter of an hour."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry[Any], stations: list[ServiceStation]
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} sewer overflows",
            update_interval=UPDATE_EVERY,
        )
        self.stations = stations
        self._checked = hass.data.setdefault(DATA_CHECKED, {})

    def told(self, station: ServiceStation) -> Overflows | None:
        """What the monitors near a station say. None when nobody could tell for an hour."""
        checked = self._checked.get(station.device_key)
        if checked is None or dt_util.utcnow() - checked.when > KNOWN_FOR:
            return None
        return checked.overflows

    async def _async_update_data(self) -> None:
        """Ask, and keep what was known where there is no answer.

        It never fails, so the entities are told each time and see when what they show is too old.
        """
        catalogue = async_get_catalogue(self.hass)
        await catalogue.async_refresh()
        wanted = [
            station
            for station in self._read_stations()
            if OFFER in catalogue.offers(station.provider.service_code)
            and station.place_in_service()
        ]
        for _ in range(MAX_ROUNDS):
            if not wanted:
                break
            try:
                wanted = await self._ask(wanted)
            except WaterlevelError as err:
                _LOGGER.debug("The sewer overflows could not be read: %s", err)
                break

    def _read_stations(self) -> list[ServiceStation]:
        """The stations the service reads: one past the number for a home would take a place."""
        if not self.stations:
            return []
        return self.stations[: self.stations[0].provider.readings.always_read]

    async def _ask(self, stations: list[ServiceStation]) -> list[ServiceStation]:
        """Ask about these stations. Returns those the service had no time for."""
        places = [place for station in stations if (place := station.place_in_service())]
        answer = await async_get_service(self.hass).overflows(places)
        now = dt_util.utcnow()
        unknown = []
        for station, given in zip(stations, answer.stations, strict=True):
            if (overflows := parse_overflows(given)) is None:
                unknown.append(station)
            else:
                self._checked[station.device_key] = Checked(overflows, now)
        return unknown if answer.is_unfinished else []
