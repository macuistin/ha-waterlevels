"""The official warnings that reach each station, as their issuers wrote them or translated.

The service reads the issuers and picks the warnings of each station. One request asks about all the
stations of a home. A warning is never made or judged here: the Flood Alert, which goes by the
user's own levels, is something else.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey

from .api import WaterlevelError
from .const import DOMAIN
from .issuers import Issuer
from .service_api import async_get_service
from .service_catalogue import async_get_catalogue
from .service_station import ServiceStation

_LOGGER = logging.getLogger(__name__)
UPDATE_EVERY = timedelta(minutes=15)
# Without an answer for longer than this nobody knows whether a warning is still in force
KNOWN_FOR = timedelta(hours=1)
# How often the service is asked again at once for what it had no time for
MAX_ROUNDS = 3


class Grade(StrEnum):
    """How serious a warning is among those of its issuer, the least first."""

    LOWEST = "lowest"
    MIDDLE = "middle"
    HIGHEST = "highest"


GRADES = list(Grade)


@dataclass(frozen=True)
class Translation:
    """The service's machine translation of a warning. A part it could not translate is None."""

    language: str
    headline: str | None
    text: str | None


@dataclass(frozen=True)
class OfficialWarning:
    """One warning in its issuer's words. Nothing is added to them and none are left out."""

    warning_id: str
    grade: Grade
    language: str
    headline: str
    text: str
    # Whether the issuer named the station or drew an outline around it, and not a wider area
    covers_station: bool
    is_about_water: bool
    place: str | None
    issued: datetime | None
    # When the issuer last said that it is so, for one with no time of issue
    confirmed: datetime | None
    starts: datetime | None
    ends: datetime | None
    # For a warning that is not in the language of this Home Assistant, where it could be had
    translation: Translation | None

    @property
    def shown_headline(self) -> str:
        """The translated headline, or the issuer's own where there is none."""
        translated = self.translation.headline if self.translation else None
        return translated or self.headline

    @property
    def shown_text(self) -> str:
        """The translated text, or the issuer's own where there is none."""
        translated = self.translation.text if self.translation else None
        return translated or self.text

    @property
    def rank(self) -> tuple[int, bool, datetime]:
        """For sorting: the most serious first, then those for the station itself."""
        starts = self.starts or datetime.min.replace(tzinfo=UTC)
        return (-GRADES.index(self.grade), not self.covers_station, starts)


@dataclass(frozen=True)
class Checked:
    """What the service said of one station, and when."""

    warnings: list[OfficialWarning]
    when: datetime


def parse_warnings(station: Any) -> list[OfficialWarning] | None:
    """The warnings of one station, or None when they are not known, which is not "none".

    One that can't be read makes the station not known, as leaving it out would hide it.
    """
    if not isinstance(station, dict) or station.get("isKnown") is not True:
        return None
    try:
        return sorted(
            (_parse_warning(each) for each in station["warnings"]), key=lambda each: each.rank
        )
    except (KeyError, TypeError, ValueError, OverflowError, OSError) as err:
        _LOGGER.debug("A warning of the service has another form: %r", err)
        return None


def _parse_warning(given: dict[str, Any]) -> OfficialWarning:
    return OfficialWarning(
        warning_id=str(given["id"]),
        grade=Grade(given["grade"]),
        language=str(given["language"]),
        headline=str(given["headline"]),
        text=str(given["text"]),
        covers_station=given["coversStation"] is True,
        is_about_water=given["isAboutWater"] is True,
        place=given.get("place"),
        issued=_moment(given.get("issued")),
        confirmed=_moment(given.get("confirmed")),
        starts=_moment(given.get("starts")),
        ends=_moment(given.get("ends")),
        translation=_parse_translation(given.get("translation")),
    )


def _parse_translation(given: Any) -> Translation | None:
    """A translation in another form is no translation: the warning itself is still good."""
    if not isinstance(given, dict) or not isinstance(given.get("language"), str):
        return None
    headline, text = (
        part if isinstance(part := given.get(name), str) and part else None
        for name in ("headline", "text")
    )
    return Translation(given["language"], headline, text) if headline or text else None


def _moment(seconds: float | None) -> datetime | None:
    return None if seconds is None else datetime.fromtimestamp(seconds, UTC)


# Kept apart from the entry, as adding a station loads that again: a warning in force must not be
# unknown for a moment, which would set off the automations that wait for it
DATA_CHECKED: HassKey[dict[str, Checked]] = HassKey(f"{DOMAIN}_official_warnings")


class OfficialWarnings(DataUpdateCoordinator[None]):
    """Asks about every station of the entry at once, and again every quarter of an hour."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry[Any], stations: list[ServiceStation]
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} official warnings",
            update_interval=UPDATE_EVERY,
        )
        self.stations = stations
        self._checked = hass.data.setdefault(DATA_CHECKED, {})
        self._cancel_end: CALLBACK_TYPE | None = None
        entry.async_on_unload(self._async_forget_end)

    def issuer(self, station: ServiceStation) -> Issuer | None:
        """Who warns at the station, None where the service reads nobody."""
        catalogue = async_get_catalogue(self.hass)
        return catalogue.issuer(station.provider.service_code)

    def in_force(self, station: ServiceStation) -> list[OfficialWarning] | None:
        """The warnings that reach a station now or soon, the most serious first.

        None when nobody could tell for an hour.
        """
        now = dt_util.utcnow()
        checked = self._checked.get(station.device_key)
        if checked is None or now - checked.when > KNOWN_FOR:
            return None
        return [each for each in checked.warnings if each.ends is None or each.ends > now]

    async def _async_update_data(self) -> None:
        """Ask, and keep what was known where there is no answer.

        It never fails, so the entities are told each time and see when what they show is too old.
        """
        await async_get_catalogue(self.hass).async_refresh()
        wanted = [
            station
            for station in self._read_stations()
            if self.issuer(station) and station.place_in_service()
        ]
        for _ in range(MAX_ROUNDS):
            if not wanted:
                break
            try:
                wanted = await self._ask(wanted)
            except WaterlevelError as err:
                _LOGGER.debug("The official warnings could not be read: %s", err)
                break
        self._watch_next_end()

    def _read_stations(self) -> list[ServiceStation]:
        """The stations the service reads: one past the number for a home would take a place."""
        if not self.stations:
            return []
        return self.stations[: self.stations[0].provider.readings.always_read]

    async def _ask(self, stations: list[ServiceStation]) -> list[ServiceStation]:
        """Ask about these stations. Returns those the service had no time for."""
        language = self.hass.config.language.split("-")[0]
        places = [place for station in stations if (place := station.place_in_service())]
        answer = await async_get_service(self.hass).official_warnings(places, language)
        now = dt_util.utcnow()
        unknown = []
        for station, given in zip(stations, answer.stations, strict=True):
            if (warnings := parse_warnings(given)) is None:
                unknown.append(station)
            else:
                self._checked[station.device_key] = Checked(warnings, now)
        return unknown if answer.is_unfinished else []

    @callback
    def _watch_next_end(self) -> None:
        """Take a warning away the moment it ends, as its issuers ask."""
        self._async_forget_end()
        now = dt_util.utcnow()
        ends = [
            each.ends
            for station in self.stations
            for each in self.in_force(station) or []
            if each.ends is not None and each.ends > now
        ]
        if ends:
            self._cancel_end = async_track_point_in_utc_time(
                self.hass, self._async_ended, min(ends)
            )

    @callback
    def _async_ended(self, _: datetime) -> None:
        self._cancel_end = None
        self.async_update_listeners()
        self._watch_next_end()

    @callback
    def _async_forget_end(self) -> None:
        if self._cancel_end is not None:
            self._cancel_end()
            self._cancel_end = None
