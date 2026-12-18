"""Finland: stations read from the Finnish Environment Institute's hydrology data."""

from __future__ import annotations

from datetime import datetime
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .api import WaterlevelError
from .const import (
    CONF_AVAILABLE_SENSORS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    SOURCE_FI,
    WATER_LEVEL,
)
from .country import CountryProvider, CountryStationCoordinator, Found
from .syke_api import DISCHARGE_QUANTITY, LEVEL_QUANTITY, SykeApi

_LOGGER = logging.getLogger(__name__)
# SYKE publishes one value a day, so a station is read every three hours (the longest
# interval the options allow) and a day-old value is not stale
SYKE_SCAN_INTERVAL = 180
SYKE_STALE_HOURS = 48


class FinlandCoordinator(CountryStationCoordinator):
    """Coordinator for one Finnish place: a Water Level, or a Discharge."""

    source = SOURCE_FI
    manufacturer = "Suomen ympäristökeskus"
    # Levels are on the gauge's own zero, and a lake gauge can read well above a river's
    threshold_limits = (-50.0, 100.0)
    default_scan_interval = SYKE_SCAN_INTERVAL
    default_stale_hours = SYKE_STALE_HOURS
    provider: FinlandProvider

    @property
    def last_reading_time(self) -> datetime | None:
        """The newest reading. A discharge station has no level, so this counts every reading."""
        return max((reading.time for reading in self._readings.values()), default=None)

    async def _async_update_data(self) -> dict[str, Any]:
        self.sensor_attrs = {}
        key = WATER_LEVEL if WATER_LEVEL in self.available_sensors else "discharge"
        quantity = LEVEL_QUANTITY if key == WATER_LEVEL else DISCHARGE_QUANTITY
        try:
            readings = await self.provider.api.readings(self.station, quantity, dt_util.utcnow())
        except WaterlevelError as err:
            _LOGGER.debug("Failed to fetch station %s: %s", self.station, err)
            readings = []
        data: dict[str, Any] = {key: self._keep_reading(key, readings[-1] if readings else None)}
        if self.last_reading_time is None:
            raise self.no_reading()
        return data


class FinlandProvider(CountryProvider):
    """Finland, from SYKE's hydrology data. A station is one place and one quantity."""

    source = SOURCE_FI
    country_name = "Finland"
    country_code = "FI"
    publisher = "Suomen ympäristökeskus"
    attribution = "Source: Finnish Environment Institute (SYKE), hydrological data."
    licence = "CC BY 4.0"
    bounds = (59.7, 19.0, 70.2, 31.7)
    coordinator_class = FinlandCoordinator

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.api = SykeApi(async_get_clientsession(hass))

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        return [
            Found(
                SOURCE_FI,
                s["station"],
                s["name"],
                s["latitude"],
                s["longitude"],
                s["river"],
                data=s,
            )
            for s in await self.api.stations()
        ]

    async def async_subentry_data(self, found: Found) -> dict[str, Any]:
        quantity = found.data["quantity"]
        await self.api.check(found.ref, quantity, dt_util.utcnow())
        details = {
            key: value
            for key, value in (
                ("river", found.river),
                ("municipality", found.data.get("municipality", "")),
            )
            if value
        }
        return {
            CONF_STATION: found.ref,
            CONF_STATION_NAME: found.name,
            CONF_AVAILABLE_SENSORS: [WATER_LEVEL if quantity == LEVEL_QUANTITY else "discharge"],
            CONF_LATITUDE: found.latitude,
            CONF_LONGITUDE: found.longitude,
            CONF_STATION_INFO: {"details": details},
        }
