"""Looking up stations already added: how each is read, and any sensor it has gained.

A station stores how it is read and its sensors when it is added. One from an earlier version is
looked up at setup, and when that isn't possible yet it waits while the others go on.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable, Mapping
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_call_later

from .api import WaterlevelError
from .const import (
    CONF_AVAILABLE_SENSORS,
    CONF_MEASUREMENTS,
    CONF_SENSORS_VERSION,
    CONF_SERIES,
    CONF_SERVICE_STATION,
    CONF_SOURCE,
    CONF_STATION_INFO,
    CONF_TO_READ,
    DOMAIN,
)
from .country import COUNTRY_PROVIDERS, CountryConfigEntry, CountryProvider, make_provider
from .issues import async_report_unlisted_station
from .service_catalogue import async_get_catalogue, async_know_countries
from .stations import Station, async_store_in_station, stations_of

_LOGGER = logging.getLogger(__name__)
# How soon the stations that wait are looked up again, which doubles each time up to the longest
LOOK_UP_AGAIN = timedelta(minutes=10)
LONGEST_WAIT = timedelta(hours=1)
# Setup waits no longer than this for look-ups. Those not done by then are tried again later
LOOK_UP_FOR = 60  # seconds
# How many stations are looked up at the same time
AT_ONCE = 5
# Published levels that merge_sensors adds to a station already stored
LOW_LEVEL_KEYS = frozenset({"mnw"})


def merge_sensors(stored: Mapping[str, Any], fresh: Mapping[str, Any]) -> dict[str, Any]:
    """A station's stored data with the sensors a new look found added to it.

    Sensors, series and details are only ever added, so a gauge that is quiet today keeps what
    it had. Everything else the station stored, such as its name and thresholds, is kept.
    """
    stored_info = stored.get(CONF_STATION_INFO) or {}
    fresh_info = fresh.get(CONF_STATION_INFO) or {}
    sensors = list(stored.get(CONF_AVAILABLE_SENSORS, []))
    sensors += [key for key in fresh.get(CONF_AVAILABLE_SENSORS, []) if key not in sensors]
    merged = {**stored, CONF_AVAILABLE_SENSORS: sensors}
    # A low-water level the station didn't have before is added too. Every other published
    # level is kept as stored, because it feeds the flood thresholds the user may rely on.
    new_low = {
        key: value
        for key, value in fresh_info.get("levels", {}).items()
        if key in LOW_LEVEL_KEYS and key not in stored_info.get("levels", {})
    }
    details = {**fresh_info.get("details", {}), **stored_info.get("details", {})}
    if CONF_SERVICE_STATION in fresh:
        merged[CONF_SERVICE_STATION] = fresh[CONF_SERVICE_STATION]
    added = {
        **({"details": details} if details else {}),
        **({"levels": {**stored_info.get("levels", {}), **new_low}} if new_low else {}),
    }
    if added:
        merged[CONF_STATION_INFO] = {**stored_info, **added}
    for names in (CONF_SERIES, CONF_MEASUREMENTS):
        if names in fresh:
            merged[names] = {**fresh[names], **stored.get(names, {})}
    return merged


def _is_due(provider: CountryProvider, station: Station) -> bool:
    if station.data.get(CONF_TO_READ):
        # Read in the background, where it holds up no setup (`read_new.py`)
        return False
    is_current = station.data.get(CONF_SENSORS_VERSION, 1) >= provider.sensors_version
    return not (is_current and provider.can_read(station))


async def async_look_up(
    hass: HomeAssistant,
    entry: ConfigEntry[Any],
    providers: Mapping[str, CountryProvider],
    stations: Iterable[Station],
) -> list[Station]:
    """Look again at every station added before its provider's last change, and store the result.

    One that can't be looked up now is left as it is, for another time. Returns the stations
    their provider's source doesn't have.
    """
    looked_up = await async_ask_about(
        providers,
        [
            station
            for station in stations
            if (provider := providers.get(station.data[CONF_SOURCE])) and _is_due(provider, station)
        ],
    )
    missing = []
    # Stored together, so that the entry loads again once and not for each station
    for station, fresh in looked_up:
        if isinstance(fresh, WaterlevelError):
            continue
        if fresh is None:
            missing.append(station)
            continue
        version = providers[station.data[CONF_SOURCE]].sensors_version
        data = {**merge_sensors(station.data, fresh), CONF_SENSORS_VERSION: version}
        async_store_in_station(hass, entry, station.station_id, data)
    return missing


type _Answer = dict[str, Any] | WaterlevelError | None


async def async_ask_about(
    providers: Mapping[str, CountryProvider], stations: list[Station]
) -> list[tuple[Station, _Answer]]:
    """What each station's source says of it now: None when it is gone, or why it isn't known.

    A few are asked about at the same time. Those with no answer after LOOK_UP_FOR are left out.
    """
    answers: dict[str, _Answer] = {}
    turns = asyncio.Semaphore(AT_ONCE)

    async def _ask(provider: CountryProvider, station: Station) -> None:
        async with turns:
            try:
                answers[station.station_id] = await provider.async_redetect(station)
            except WaterlevelError as err:
                _LOGGER.debug("Could not look again at %s: %s", station.title, err)
                answers[station.station_id] = err

    async def _ask_country(source: str) -> None:
        provider = providers[source]
        mine = [station for station in stations if station.data[CONF_SOURCE] == source]
        try:
            await provider.async_know_stations()
        except WaterlevelError as err:
            # Asked once: without its list, none of the country's stations can be looked up
            _LOGGER.debug("Could not look again at the stations of %s: %s", source, err)
            answers.update({station.station_id: err for station in mine})
            return
        await asyncio.gather(*(_ask(provider, station) for station in mine))

    try:
        async with asyncio.timeout(LOOK_UP_FOR):
            await asyncio.gather(
                *(_ask_country(each) for each in {s.data[CONF_SOURCE]: None for s in stations})
            )
    except TimeoutError:
        _LOGGER.debug("Looking stations up took too long, so the rest wait")
    return [(each, answers[each.station_id]) for each in stations if each.station_id in answers]


class WaitingStations:
    """The stations that could not be looked up, tried again now and then until they can be.

    The stations that are read go on undisturbed: the entry loads again only once one of these
    was found.
    """

    def __init__(
        self, hass: HomeAssistant, entry: CountryConfigEntry, waiting: Iterable[Station]
    ) -> None:
        self._hass = hass
        self._entry = entry
        self._waiting = {station.station_id for station in waiting}
        self._wait = LOOK_UP_AGAIN
        self._stop_timer = async_call_later(hass, self._wait, self._async_time_is_up)
        entry.async_on_unload(self._async_stop)

    @callback
    def _async_stop(self) -> None:
        self._stop_timer()

    @callback
    def _async_time_is_up(self, _: datetime) -> None:
        self._entry.async_create_background_task(
            self._hass, self._async_look_again(), f"{DOMAIN} waiting stations"
        )

    async def _async_look_again(self) -> None:
        """Look the stations up. Storing what was found makes the entry load again."""
        stations = self._still_waiting()
        sources = {station.data[CONF_SOURCE] for station in stations}
        await async_know_countries(self._hass, self._entry, sources)
        providers = {
            source: make_provider(self._hass, source)
            for source in sources
            if source in COUNTRY_PROVIDERS
        }
        if any(
            source in providers and providers[source].can_read(station)
            for station in stations
            if (source := station.data[CONF_SOURCE])
        ):
            # Only its country was missing, so nothing is stored that would load the entry again
            self._hass.config_entries.async_schedule_reload(self._entry.entry_id)
            return
        unlisted = await async_look_up(self._hass, self._entry, providers, stations)
        for station in [*unlisted, *of_no_country(self._hass, stations)]:
            async_report_unlisted_station(self._hass, self._entry, station)
            self._waiting.discard(station.station_id)
        if self._still_waiting():
            self._wait = min(self._wait * 2, LONGEST_WAIT)
            self._stop_timer = async_call_later(self._hass, self._wait, self._async_time_is_up)

    def _still_waiting(self) -> list[Station]:
        return [each for each in stations_of(self._entry) if each.station_id in self._waiting]


def of_no_country(hass: HomeAssistant, stations: Iterable[Station]) -> list[Station]:
    """The stations of a country the service no longer has, once it has said which it has."""
    if not async_get_catalogue(hass).is_current:
        return []
    return [each for each in stations if each.data[CONF_SOURCE] not in COUNTRY_PROVIDERS]
