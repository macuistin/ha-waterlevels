"""Norway: stations read from NVE's HydAPI with the user's own API key."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .api import WaterlevelAuthError, WaterlevelError
from .const import (
    CONF_AVAILABLE_SENSORS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    DOMAIN,
    NVE_KEY_URL,
    NVE_WEB_URL,
    SOURCE_NO,
    TREND_RATE,
    WATER_LEVEL,
)
from .coordinator import trend_rate
from .country import CountryProvider, CountryStationCoordinator, Found
from .nve_api import NveApi

_LOGGER = logging.getLogger(__name__)
# Readings are hourly means, so a station is read every 30 minutes
NVE_SCAN_INTERVAL = 30
NVE_ATTRIBUTION = (
    "Source: Norwegian Water Resources and Energy Directorate (NVE), HydAPI. "
    "Licensed under the Norwegian Licence for Open Government Data (NLOD)."
)


class NorwayCoordinator(CountryStationCoordinator):
    """Coordinator for one Norwegian station's level, discharge and water temperature."""

    source = SOURCE_NO
    manufacturer = "Norwegian Water Resources and Energy Directorate (NVE)"
    attribution = NVE_ATTRIBUTION
    # Levels are on each gauge's own zero, in metres
    threshold_limits = (-50.0, 2500.0)
    default_scan_interval = NVE_SCAN_INTERVAL
    # A station can have only a discharge
    reading_keys = (WATER_LEVEL, "discharge")
    provider: NorwayProvider

    @property
    def configuration_url(self) -> str | None:
        return NVE_WEB_URL

    async def _async_update_data(self) -> dict[str, Any]:
        self.sensor_attrs = {}
        try:
            series = await self.provider.api.readings(self.station)
        except WaterlevelAuthError as err:
            # Home Assistant asks for a new key
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN,
                translation_key="auth_failed",
                translation_placeholders={"country": self.provider.country_name},
            ) from err
        except WaterlevelError as err:
            _LOGGER.debug("Failed to fetch station %s: %s", self.station, err)
            series = {}
        data: dict[str, Any] = {
            key: self._keep_reading(key, readings[-1] if readings else None)
            for key, readings in series.items()
            if key in self.available_sensors
        }
        for key in self.available_sensors:
            if key not in data:
                data[key] = self._keep_reading(key, None)
        if self.last_reading_time is None:
            raise self.no_reading()
        data[TREND_RATE] = trend_rate(series.get(WATER_LEVEL, []))
        return data


class NorwayProvider(CountryProvider):
    """Norway, from NVE's HydAPI. Needs the user's own key; a station is one request."""

    source = SOURCE_NO
    country_name = "Norway"
    country_code = "NO"
    publisher = "Norwegian Water Resources and Energy Directorate (NVE)"
    attribution = NVE_ATTRIBUTION
    licence = "NLOD"
    bounds = (57.9, 4.4, 71.3, 31.2)
    # Mainland gauges; Svalbard's are far north of these
    home_areas = ((57.9, 4.4, 71.3, 31.2),)
    search_start = (61.0, 9.5)
    needs_api_key = True
    api_key_url = NVE_KEY_URL
    coordinator_class = NorwayCoordinator

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.api = NveApi(async_get_clientsession(hass), lambda: self.api_key)

    async def async_check_key(self) -> None:
        await self.api.check_key()

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        return [
            Found(SOURCE_NO, s["station"], s["name"], s["latitude"], s["longitude"], data=s)
            for s in await self.api.stations(dt_util.utcnow())
        ]

    async def async_subentry_data(self, found: Found) -> dict[str, Any]:
        sensors = await self.api.sensors(found.ref)
        return {
            CONF_STATION: found.ref,
            CONF_STATION_NAME: found.name,
            CONF_AVAILABLE_SENSORS: sensors,
            CONF_LATITUDE: found.latitude,
            CONF_LONGITUDE: found.longitude,
            CONF_STATION_INFO: {"details": {}},
        }
