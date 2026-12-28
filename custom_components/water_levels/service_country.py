"""The countries the Water Levels service reads, each still known by the source it had here.

A country's provider and coordinator from before the service say how its stations appear.
`through_service` puts the service in front of them for finding and reading stations. What the
service doesn't list is still read from the publisher by the country's own provider.
"""

from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Any, ClassVar

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant

from .api import StationNotFound, WaterlevelError
from .const import (
    CONF_AVAILABLE_SENSORS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_MEASUREMENTS,
    CONF_READ_BY,
    CONF_RLOI_ID,
    CONF_SERVICE_STATION,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    READ_BY_INTEGRATION,
    READ_BY_SERVICE,
    SOURCE_CZ,
    SOURCE_EA,
    SOURCE_FI,
    SOURCE_PEGELONLINE,
    SOURCE_SI,
)
from .coordinator import StationCoordinator
from .country import CountryProvider, CountryRuntime, Found
from .service_api import async_get_service, series_path
from .service_readings import SharedReadings
from .service_sensors import MAY_MEASURE, sensor_key
from .service_station import ServiceStation

_LOGGER = logging.getLogger(__name__)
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


class ServiceCountryProvider(CountryProvider):
    """A country whose stations are found and read through the service."""

    service_code: ClassVar[str]
    has_levels: ClassVar[bool]
    has_days: ClassVar[bool]
    # The provider that reads the publisher itself
    own_provider: ClassVar[type[CountryProvider]]
    service_coordinator: ClassVar[type[ServiceStation]]
    # No user needs a key: the service has its own
    needs_api_key = False

    def __init__(self, hass: HomeAssistant) -> None:
        # Not the country's own: that one makes the publisher's client, used only by `own`
        CountryProvider.__init__(self, hass)
        self.client = async_get_service(hass)
        self.readings = SharedReadings(self.client)
        self._own: CountryProvider | None = None

    @property
    def own(self) -> CountryProvider:
        """The provider that reads the publisher itself, for a station the service lacks."""
        if self._own is None:
            self._own = self.own_provider(self.hass)
        return self._own

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        return [self._found(station) for station in await self.client.stations(self.service_code)]

    def _found(self, station: dict[str, Any]) -> Found:
        return Found(
            self.source,
            self._refs(station)[0],
            station["name"],
            station["lat"],
            station["lon"],
            station.get("river", ""),
            station,
        )

    def _refs(self, station: dict[str, Any]) -> list[str]:
        """The numbers a station of the service has or had here, the one for a new one first."""
        if self.source != SOURCE_FI:
            return [station["id"]]
        return [str(station[place]) for place in FINNISH_PLACES if place in station]

    async def async_subentry_data(self, found: Found) -> dict[str, Any]:
        station = found.data or await self._station(found.ref)
        if station is None:
            raise StationNotFound(f"The service has no station {found.ref}")
        measurements = await self._measured(station)
        return {
            CONF_STATION: found.ref,
            CONF_STATION_NAME: found.name or station["name"],
            CONF_LATITUDE: station["lat"],
            CONF_LONGITUDE: station["lon"],
            CONF_READ_BY: READ_BY_SERVICE,
            CONF_SERVICE_STATION: station["id"],
            CONF_AVAILABLE_SENSORS: list(measurements),
            CONF_MEASUREMENTS: measurements,
            CONF_STATION_INFO: await self._station_info(station),
            **self._page(station),
        }

    async def async_redetect(self, subentry: ConfigSubentry) -> dict[str, Any] | None:
        """Look a station up in the service: how it is read, and any sensor it has gained."""
        ref = subentry.data[CONF_STATION]
        station = await self._station(ref)
        if station is None:
            return {CONF_READ_BY: READ_BY_INTEGRATION} if self.own_provider.reads_itself else None
        try:
            measurements = await self._measured(station)
        except StationNotFound:
            # Silent today, and still the same gauge
            measurements = self._by_key(self._listed(station))
        if self.source == SOURCE_FI:
            # Its level and its flow were two stations here, and each stays what it was
            had = subentry.data[CONF_AVAILABLE_SENSORS]
            measurements = {key: name for key, name in measurements.items() if key in had}
        return {
            CONF_READ_BY: READ_BY_SERVICE,
            CONF_SERVICE_STATION: station["id"],
            CONF_AVAILABLE_SENSORS: list(measurements),
            CONF_MEASUREMENTS: measurements,
        }

    async def _station(self, ref: str) -> dict[str, Any] | None:
        stations = await self.client.stations(self.service_code)
        return next((station for station in stations if ref in self._refs(station)), None)

    async def _measured(self, station: dict[str, Any]) -> dict[str, str]:
        """The service's name of each sensor the station has, once one of them has been read."""
        listed = self._listed(station)
        possible = [name for name in MAY_MEASURE.get(self.source, ()) if name not in listed]
        names = {name: self._path(station, name) for name in [*listed, *possible]}
        answers = await self.client.batch({path: None for path in names.values()})
        if not answers:
            raise WaterlevelError(f"The service could not read station {station['id']}")
        reporting = {name for name, path in names.items() if path in answers}
        reporting = {name for name in reporting if answers[names[name]].readings}
        # Rain or a battery alone doesn't make a river gauge
        if not reporting.intersection([*station["sensors"], *possible]):
            raise StationNotFound(f"No recent reading for station {station['id']}")
        return self._by_key([name for name in names if name in listed or name in reporting])

    @staticmethod
    def _listed(station: dict[str, Any]) -> list[str]:
        """What the station measures: of the river first, then the wind, the rain and so on."""
        return [*station["sensors"], *station.get("alsoMeasured", ())]

    def _by_key(self, names: list[str]) -> dict[str, str]:
        """The service's names of the measurements we have a sensor for, by its key."""
        sensors = ((sensor_key(self.source, name), name) for name in names)
        return {key: name for key, name in sensors if key is not None}

    def _path(self, station: dict[str, Any], measurement: str) -> str:
        return series_path(self.service_code, station["id"], measurement)

    async def _station_info(self, station: dict[str, Any]) -> dict[str, Any]:
        details = {"river": station["river"]} if station.get("river") else {}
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

    def _page(self, station: dict[str, Any]) -> dict[str, str]:
        """The number of an English station's page, which isn't the station's own."""
        if self.source == SOURCE_EA and "page" in station:
            return {CONF_RLOI_ID: station["page"]}
        return {}

    def create_coordinator(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry[CountryRuntime],
        subentry: ConfigSubentry,
    ) -> StationCoordinator:
        """The station's reader. One not looked up yet is read as it was before the service."""
        by_service = subentry.data.get(CONF_READ_BY) == READ_BY_SERVICE
        if by_service or not self.own_provider.reads_itself:
            return self.service_coordinator(hass, entry, subentry, self)
        return self.own.create_coordinator(hass, entry, subentry)


def through_service(own: type[CountryProvider], country: ServiceCountry) -> type[CountryProvider]:
    """The country's provider, with its stations found and read through the service."""
    name = own.__name__
    coordinator = type(
        f"Service{own.coordinator_class.__name__}",
        (ServiceStation, own.coordinator_class),
        # Every publisher is named on its stations, as setup asks for no country and names none
        {"attribution": own.attribution},
    )
    return type(
        f"Service{name}",
        (ServiceCountryProvider, own),
        {
            "__doc__": own.__doc__,
            "service_code": country.code,
            "has_levels": country.has_levels,
            "has_days": country.has_days,
            "own_provider": own,
            "service_coordinator": coordinator,
            "sensors_version": own.sensors_version + 1,
        },
    )
