"""Colombia: stations read from IDEAM's river levels on the national open data portal."""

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
    IDEAM_WEB_URL,
    SOURCE_CO,
    TREND_RATE,
    WATER_LEVEL,
)
from ...coordinator import trend_rate
from ...country import CountryProvider, CountryStationCoordinator, Found
from .api import IdeamApi

_LOGGER = logging.getLogger(__name__)
IDEAM_ATTRIBUTION = (
    "Source: Instituto de Hidrología, Meteorología y Estudios Ambientales (IDEAM), datos.gov.co. "
    "Raw data, not validated."
)
# The portal is filled in a daily batch, so a station is read every 3 hours
IDEAM_SCAN_INTERVAL = 180
# Its newest value is a day or two old, so a reading is stale only after three days
IDEAM_STALE_HOURS = 72


class ColombiaCoordinator(CountryStationCoordinator):
    """Coordinator for one Colombian station's Water Level."""

    source = SOURCE_CO
    manufacturer = "IDEAM"
    attribution = IDEAM_ATTRIBUTION
    # Levels are metres above the gauge's own reference, up to the big rivers' floods
    threshold_limits = (-5.0, 100.0)
    default_scan_interval = IDEAM_SCAN_INTERVAL
    default_stale_hours = IDEAM_STALE_HOURS
    provider: ColombiaProvider

    @property
    def configuration_url(self) -> str | None:
        return IDEAM_WEB_URL

    async def _async_update_data(self) -> dict[str, Any]:
        self.sensor_attrs = {}
        try:
            levels = await self.provider.api.levels(self.station)
        except WaterlevelError as err:
            _LOGGER.debug("Failed to fetch station %s: %s", self.station, err)
            levels = []
        data: dict[str, Any] = {
            WATER_LEVEL: self._keep_reading(WATER_LEVEL, levels[-1] if levels else None)
        }
        if self.last_reading_time is None:
            raise self.no_reading()
        data[TREND_RATE] = trend_rate(levels)
        return data


class ColombiaProvider(CountryProvider):
    """Colombia, from IDEAM's raw river levels. A station is one request."""

    source = SOURCE_CO
    country_name = "Colombia"
    country_code = "CO"
    publisher = "IDEAM"
    attribution = IDEAM_ATTRIBUTION
    licence = "Creative Commons Attribution-ShareAlike 4.0"
    bounds = (-4.3, -79.1, 13.5, -66.8)
    coordinator_class = ColombiaCoordinator

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.api = IdeamApi(async_get_clientsession(hass))

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        return [
            Found(
                SOURCE_CO,
                s["station"],
                s["name"],
                s["latitude"],
                s["longitude"],
                s["zone"],
                data=s,
            )
            for s in await self.api.stations()
        ]

    async def async_subentry_data(self, found: Found) -> dict[str, Any]:
        await self.api.check(found.ref, dt_util.utcnow())
        details = {
            key: value
            for key, value in (
                ("department", found.data["department"]),
                ("municipality", found.data["municipality"]),
                ("hydrographic_zone", found.data["zone"]),
            )
            if value
        }
        return {
            CONF_STATION: found.ref,
            CONF_STATION_NAME: found.name,
            CONF_AVAILABLE_SENSORS: [WATER_LEVEL],
            CONF_LATITUDE: found.latitude,
            CONF_LONGITUDE: found.longitude,
            CONF_STATION_INFO: {"details": details},
        }
