"""Lithuania: stations read from the Lithuanian Hydrometeorological Service's open API."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from ...api import WaterlevelError
from ...const import (
    CONF_AVAILABLE_SENSORS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    SOURCE_LT,
    TREND_RATE,
    WATER_LEVEL,
)
from ...coordinator import trend_rate
from ...country import CountryProvider, CountryStationCoordinator, Found
from .api import LhmtApi

_LOGGER = logging.getLogger(__name__)
# Gauges report once an hour, so a station is read every 30 minutes
LHMT_SCAN_INTERVAL = 30


class LithuaniaCoordinator(CountryStationCoordinator):
    """Coordinator for one Lithuanian station's Water Level and Water Temperature."""

    source = SOURCE_LT
    manufacturer = "Lietuvos hidrometeorologijos tarnyba"
    # Levels are on the gauge's own zero, in metres
    threshold_limits = (-50.0, 100.0)
    default_scan_interval = LHMT_SCAN_INTERVAL
    provider: LithuaniaProvider

    async def _async_update_data(self) -> dict[str, Any]:
        self.sensor_attrs = {}
        try:
            mine = await self.provider.api.readings(self.station)
        except WaterlevelError as err:
            _LOGGER.debug("Failed to fetch station %s: %s", self.station, err)
            mine = {"level": [], "temperature": []}
        levels = mine["level"]
        data: dict[str, Any] = {
            WATER_LEVEL: self._keep_reading(WATER_LEVEL, levels[-1] if levels else None)
        }
        if "water_temperature" in self.available_sensors:
            temps = mine["temperature"]
            data["water_temperature"] = self._keep_reading(
                "water_temperature", temps[-1] if temps else None
            )
        if self.last_reading_time is None:
            raise self.no_reading()
        data[TREND_RATE] = trend_rate(levels)
        return data


class LithuaniaProvider(CountryProvider):
    """Lithuania, from LHMT's open API. A station is one request."""

    source = SOURCE_LT
    country_name = "Lithuania"
    country_code = "LT"
    publisher = "Lietuvos hidrometeorologijos tarnyba"
    attribution = "Source: Lithuanian Hydrometeorological Service (LHMT), meteo.lt."
    licence = "CC BY-SA 4.0"
    bounds = (53.8, 20.9, 56.5, 26.9)
    coordinator_class = LithuaniaCoordinator

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.api = LhmtApi(async_get_clientsession(hass))

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        return [
            Found(
                SOURCE_LT,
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
        available = await self.api.sensors(found.ref, dt_util.utcnow())
        return {
            CONF_STATION: found.ref,
            CONF_STATION_NAME: found.name,
            CONF_AVAILABLE_SENSORS: available,
            CONF_LATITUDE: found.latitude,
            CONF_LONGITUDE: found.longitude,
            CONF_STATION_INFO: {"details": {"water_body": found.river} if found.river else {}},
        }
