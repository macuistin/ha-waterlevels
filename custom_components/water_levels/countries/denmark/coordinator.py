"""Denmark: stations read from Danmarks Miljøportal's VanDa hydrometry API."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from ...api import Reading, WaterlevelError
from ...const import (
    CONF_AVAILABLE_SENSORS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_MEASUREMENT_POINT,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    SOURCE_DK,
    TREND_RATE,
    VANDAH_WEB_URL,
    WATER_LEVEL,
)
from ...coordinator import trend_rate
from ...country import CountryProvider, CountryStationCoordinator, Found
from .api import ENDPOINTS, VandahApi

_LOGGER = logging.getLogger(__name__)
VANDAH_ATTRIBUTION = (
    "Source: Danmarks Miljøportal, VanDa. Indeholder data, som benyttes i henhold til "
    "vilkår for brug af danske offentlige data."
)


class DenmarkCoordinator(CountryStationCoordinator):
    """Coordinator for one Danish station's water level and discharge."""

    source = SOURCE_DK
    manufacturer = "Danmarks Miljøportal"
    attribution = VANDAH_ATTRIBUTION
    # Levels are staff gauge readings in metres, from a gauge's own zero
    threshold_limits = (-10.0, 50.0)
    # A station can have only a discharge
    reading_keys = (WATER_LEVEL, "discharge")
    provider: DenmarkProvider

    @property
    def configuration_url(self) -> str | None:
        return VANDAH_WEB_URL

    async def _async_update_data(self) -> dict[str, Any]:
        self.sensor_attrs = {}
        now = dt_util.utcnow()
        point = int(self.entry_data[CONF_MEASUREMENT_POINT])
        series: dict[str, list[Reading]] = {}
        for sensor in ENDPOINTS:
            if sensor not in self.available_sensors:
                continue
            try:
                series[sensor] = await self.provider.api.readings(
                    (self.station, point), sensor, now
                )
            except WaterlevelError as err:
                _LOGGER.debug("Failed to fetch %s for station %s: %s", sensor, self.station, err)
                series[sensor] = []
        data: dict[str, Any] = {
            sensor: self._keep_reading(sensor, readings[-1] if readings else None)
            for sensor, readings in series.items()
        }
        if self.last_reading_time is None:
            raise self.no_reading()
        data[TREND_RATE] = trend_rate(series.get(WATER_LEVEL, []))
        return data


class DenmarkProvider(CountryProvider):
    """Denmark, from the VanDa hydrometry API. A station is one request a sensor."""

    source = SOURCE_DK
    country_name = "Denmark"
    country_code = "DK"
    publisher = "Danmarks Miljøportal"
    attribution = VANDAH_ATTRIBUTION
    licence = "Danish public data terms of use"
    bounds = (54.5, 8.0, 57.8, 15.2)
    coordinator_class = DenmarkCoordinator
    # 2: battery voltage
    sensors_version = 2

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.api = VandahApi(async_get_clientsession(hass))

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        return [
            Found(
                SOURCE_DK,
                s["station"],
                s["name"],
                s["latitude"],
                s["longitude"],
                s["river"],
                data=s,
            )
            for s in await self.api.stations(dt_util.utcnow())
        ]

    async def async_subentry_data(self, found: Found) -> dict[str, Any]:
        point = int(found.data["point"])
        sensors = await self.api.sensors(
            (found.ref, point), found.data["sensors"], dt_util.utcnow()
        )
        return {
            CONF_STATION: found.ref,
            CONF_STATION_NAME: found.name,
            CONF_AVAILABLE_SENSORS: sensors,
            CONF_MEASUREMENT_POINT: point,
            CONF_LATITUDE: found.latitude,
            CONF_LONGITUDE: found.longitude,
            CONF_STATION_INFO: {"details": {"water_body": found.river} if found.river else {}},
        }
