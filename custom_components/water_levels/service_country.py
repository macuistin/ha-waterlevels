"""The countries the Water Levels service reads, each still known by the source it had here.

A country's provider and coordinator say how its stations appear. `through_service` puts the
service in front of them for finding and reading stations.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import timedelta
import logging
from typing import Any, ClassVar

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .api import Reading, StationNotFound, TooManyChanges, WaterlevelError
from .away_from_water import measured_away_from_water
from .const import (
    CONF_AVAILABLE_SENSORS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_MEASUREMENTS,
    CONF_RLOI_ID,
    CONF_SERVICE_STATION,
    CONF_SILENT_WHEN_ADDED,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    CONF_TO_READ,
    SOURCE_CZ,
    SOURCE_EA,
    SOURCE_FI,
    SOURCE_PEGELONLINE,
    SOURCE_SI,
)
from .country import CountryProvider, Found
from .read_beside import ReadBeside
from .service_api import QUIET_SINCE, Series, ServiceFull, async_get_service
from .service_readings import MAX_ROUNDS, SharedReadings
from .service_sensors import MAY_MEASURE, sensor_key
from .service_station import ServiceStation
from .stations import Station

_LOGGER = logging.getLogger(__name__)
# A sensor that the integration reads itself and that sent nothing for so long is not added
SILENT_AFTER = timedelta(days=7)
# How long adding a station listens for the service to refuse it
REFUSED_WITHIN = 3  # seconds
TOO_MANY_CHANGES = "The service reads no more different stations for this home now"
# Raise this when the service gives a measurement that is new to the stations already added
SERVICE_SENSORS_VERSION = 3
# Finland's stations had SYKE's number of the place that measures, one for each quantity
FINNISH_PLACES = ("level", "flow")
# Where a source's own names of its flood levels are kept, as its stations always had them
LEVEL_NAMES = {
    SOURCE_PEGELONLINE: {"meanLowWater": "mnw"},
    SOURCE_CZ: {"watch": "spa1", "alert": "spa2", "serious": "spa3"},
    SOURCE_SI: {"watch": "vv1", "alert": "vv2", "serious": "vv3"},
}


@dataclass(frozen=True)
class ServiceCountry:
    """What the service offers of a country, and its code there."""

    code: str
    has_levels: bool = False
    has_days: bool = False
    # Whether it passes on what the publisher says of a station itself, such as its town
    has_details: bool = False
    # Whether it tells of the floods before
    has_floods: bool = False
    # Whether it is among the countries the service describes and outlines
    is_described: bool = True


class SensorsUnread(WaterlevelError):
    """Nothing came from a station, and not all of its own series were answered."""


class ServiceCountryProvider(CountryProvider):
    """A country whose stations are found and read through the service."""

    service_code: ClassVar[str]
    has_levels: ClassVar[bool]
    has_days: ClassVar[bool]
    has_details: ClassVar[bool]
    has_floods: ClassVar[bool]

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.client = async_get_service(hass)
        self.readings = SharedReadings(self.client)
        self.beside: ReadBeside | None = self.beside_class(hass) if self.beside_class else None

    async def async_stations(self) -> list[Found]:
        return [self._found(station) for station in await self._listed_stations()]

    async def _listed_stations(self) -> list[dict[str, Any]]:
        """The service's stations, then those only the integration can read."""
        stations = await self.client.stations(self.service_code)
        if self.beside is None:
            return stations
        try:
            more = await self.beside.stations()
        except WaterlevelError as err:
            _LOGGER.debug("Only the service's stations of %s are known: %s", self.source, err)
            return stations
        known = {station["id"] for station in stations}
        return [*stations, *(station for station in more if station["id"] not in known)]

    def _found(self, station: dict[str, Any]) -> Found:
        return Found(
            self.source,
            self._refs(station)[0],
            station["name"],
            station["lat"],
            station["lon"],
            station.get("river", ""),
            station,
            away_from_water=self._away_from_water(station),
        )

    def measured_sensors(self, found: Found) -> list[str]:
        return list(self._by_key(self._listed(found.data)))

    def _away_from_water(self, station: dict[str, Any]) -> str:
        """The sensor of what a rain gauge, a borehole or a weather station is there for."""
        measured = measured_away_from_water(self._listed(station))
        return (sensor_key(self.source, measured) or "") if measured else ""

    def _refs(self, station: dict[str, Any]) -> list[str]:
        """The numbers a station of the service has or had here, the one for a new one first."""
        if self.source != SOURCE_FI:
            return [station["id"]]
        places = [str(station[place]) for place in FINNISH_PLACES if place in station]
        # A place that measures only ice or the water's temperature has a number of its own
        return places or [station["id"]]

    def unread_station_data(self, found: Found) -> dict[str, Any] | None:
        if not (station := found.data):
            return None
        return {
            CONF_STATION: found.ref,
            CONF_STATION_NAME: found.name or station["name"],
            CONF_LATITUDE: station["lat"],
            CONF_LONGITUDE: station["lon"],
            CONF_TO_READ: True,
        }

    async def async_check_may_read(self, found: Found) -> None:
        series = [self._series(found.data, name) for name in self._listed(found.data)]
        if not series:
            return
        try:
            # A refusal is answered at once. The readings of a slow publisher aren't waited for
            async with asyncio.timeout(REFUSED_WITHIN):
                newest = await self.client.newest(series)
        except ServiceFull:
            raise
        except (TimeoutError, WaterlevelError):
            return
        if newest.refused:
            raise TooManyChanges(TOO_MANY_CHANGES)

    async def async_station_data(self, found: Found) -> dict[str, Any]:
        station = found.data or await self._station(found.ref)
        if station is None:
            raise StationNotFound(f"The service has no station {found.ref}")
        measurements, silent = await self._measured_or_listed(station)
        try:
            beside = await self._sensors_beside(station, measurements)
        except WaterlevelError as err:
            if not measurements:
                raise
            # What the service gives is worth adding. Looking at the station again finds the rest
            _LOGGER.debug("Could not read more of station %s: %s", station["id"], err)
            beside = []
        sensors = [*measurements, *beside]
        if not sensors:
            raise StationNotFound(f"No recent reading for station {station['id']}")
        return {
            CONF_STATION: found.ref,
            CONF_STATION_NAME: found.name or station["name"],
            CONF_LATITUDE: station["lat"],
            CONF_LONGITUDE: station["lon"],
            CONF_SERVICE_STATION: station["id"],
            CONF_AVAILABLE_SENSORS: sensors,
            CONF_MEASUREMENTS: measurements,
            CONF_STATION_INFO: await self._station_info(station),
            **self._page(station),
            **({CONF_SILENT_WHEN_ADDED: True} if silent else {}),
        }

    async def _measured_or_listed(self, station: dict[str, Any]) -> tuple[dict[str, str], bool]:
        """The station's sensors, and whether its gauge is silent.

        A silent gauge can still be added: it has everything it is listed with, and fills in if it
        reports again. A station that couldn't be read is not known to be silent.
        """
        try:
            return await self._measured(station), False
        except StationNotFound:
            return self._by_key(self._listed(station)), True

    async def async_know_stations(self) -> None:
        await self.client.stations(self.service_code)

    async def async_redetect(self, saved: Station) -> dict[str, Any] | None:
        """Look a station up in the service: how it is read, and any sensor it has gained."""
        ref = saved.data[CONF_STATION]
        station = await self._station(ref)
        if station is None:
            return None
        try:
            measurements = await self._measured(station)
        except (StationNotFound, SensorsUnread):
            # Silent today, and still the same gauge
            measurements = self._by_key(self._listed(station))
        if self.source == SOURCE_FI:
            # Its level and its flow were two stations here, and each stays what it was
            had = saved.data[CONF_AVAILABLE_SENSORS]
            measurements = {key: name for key, name in measurements.items() if key in had}
        return {
            CONF_SERVICE_STATION: station["id"],
            CONF_AVAILABLE_SENSORS: [
                *measurements,
                *await self._sensors_beside(station, measurements),
            ],
            CONF_MEASUREMENTS: measurements,
            CONF_STATION_INFO: {"details": await self._details(station)},
        }

    async def _sensors_beside(
        self, station: dict[str, Any], measurements: dict[str, str]
    ) -> list[str]:
        """The sensors that the integration reads itself: what the service doesn't give."""
        if self.beside is None:
            return []
        newest = await self.beside.newest(station["id"])
        silent_since = dt_util.utcnow() - SILENT_AFTER
        return [
            key
            for key, reading in newest.items()
            if key not in measurements and reading.time >= silent_since
        ]

    async def _station(self, ref: str) -> dict[str, Any] | None:
        stations = await self._listed_stations()
        return next((station for station in stations if ref in self._refs(station)), None)

    async def _measured(self, station: dict[str, Any]) -> dict[str, str]:
        """The service's name of each sensor the station has, once one of them has been read."""
        listed = self._listed(station)
        if not listed:
            return {}
        possible = [name for name in MAY_MEASURE.get(self.source, ()) if name not in listed]
        names = {name: self._series(station, name) for name in [*listed, *possible]}
        readings = await self._newest_of(list(names.values()))
        if not readings:
            raise WaterlevelError(f"The service could not read station {station['id']}")
        reporting = {name for name, series in names.items() if readings.get(series)}
        # Rain or a battery alone doesn't make a river gauge, but some places have no river
        own = station["sensors"] or listed
        if not reporting.intersection([*own, *possible]):
            # Silent only once each of its own was answered: a slow publisher is no dead gauge
            if any(names[name] not in readings for name in own):
                raise SensorsUnread(f"The service could not read all of station {station['id']}")
            raise StationNotFound(f"No recent reading for station {station['id']}")
        return self._by_key([name for name in names if name in listed or name in reporting])

    async def _newest_of(self, wanted: list[Series]) -> dict[Series, list[Reading]]:
        """The readings of each series, asking again for what the service had no time for."""
        readings: dict[Series, list[Reading]] = {}
        for _ in range(MAX_ROUNDS):
            newest = await self.client.newest(wanted)
            if newest.refused:
                raise TooManyChanges(TOO_MANY_CHANGES)
            readings |= newest.readings
            if not (wanted := newest.put_off):
                break
        return readings

    @staticmethod
    def _listed(station: dict[str, Any]) -> list[str]:
        """What the station measures: of the river first, then the wind, the rain and so on."""
        return [*station["sensors"], *station.get("alsoMeasured", ())]

    def _by_key(self, names: list[str]) -> dict[str, str]:
        """The service's names of the measurements we have a sensor for, by its key."""
        sensors = ((sensor_key(self.source, name), name) for name in names)
        return {key: name for key, name in sensors if key is not None}

    def _series(self, station: dict[str, Any], measurement: str) -> Series:
        return Series(self.service_code, station["id"], measurement)

    async def _station_info(self, station: dict[str, Any]) -> dict[str, Any]:
        details = await self._details(station)
        if not self.has_levels:
            return {"details": details}
        try:
            levels = await self.client.levels(self.service_code, station["id"])
        except WaterlevelError as err:
            # The levels are only a start for the thresholds, which the user can set
            _LOGGER.debug("No levels for %s station %s: %s", self.source, station["id"], err)
            return {"details": details}
        names = LEVEL_NAMES.get(self.source, {})
        return {
            "details": details,
            "levels": {names.get(stage, stage): level for stage, level in levels.items()},
        }

    async def _details(self, station: dict[str, Any]) -> dict[str, str | float]:
        """What is known of the station itself. Its river is the one the list names."""
        river = {"river": station["river"]} if station.get("river") else {}
        if not self.has_details:
            return river
        try:
            details = await self.client.details(self.service_code, station["id"])
            # Not kept with the station, as the gauge may report again tomorrow
            details.pop(QUIET_SINCE, None)
            return {**details, **river}
        except WaterlevelError as err:
            # They are only shown, so a station is added and read without them
            _LOGGER.debug("No details of %s station %s: %s", self.source, station["id"], err)
            return river

    def _page(self, station: dict[str, Any]) -> dict[str, str]:
        """The number of an English station's page, which isn't the station's own."""
        if self.source == SOURCE_EA and "page" in station:
            return {CONF_RLOI_ID: station["page"]}
        return {}

    def can_read(self, station: Station) -> bool:
        """Whether the station has been found in the service."""
        return CONF_SERVICE_STATION in station.data


def through_service(
    shown: type[CountryProvider], country: ServiceCountry
) -> type[ServiceCountryProvider]:
    """The country's provider, with its stations found and read through the service."""
    coordinator = type(
        f"Service{shown.coordinator_class.__name__}",
        (ServiceStation, shown.coordinator_class),
        # Every publisher is named on its stations, as setup asks for no country and names none
        {"attribution": shown.attribution},
    )
    return type(
        f"Service{shown.__name__}",
        (ServiceCountryProvider, shown),
        {
            "__doc__": shown.__doc__,
            "service_code": country.code,
            "has_levels": country.has_levels,
            "has_days": country.has_days,
            "has_details": country.has_details,
            "has_floods": country.has_floods,
            "coordinator_class": coordinator,
            # Raised for the service itself, and again when it began to read everything that is
            # published, so that each station is looked up in it once more
            "sensors_version": shown.sensors_version + SERVICE_SENSORS_VERSION,
        },
    )
