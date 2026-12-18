"""Switzerland: stations read from the FOEN's hydrological data through Existenz."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .api import Reading
from .const import (
    CONF_AVAILABLE_SENSORS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    FOEN_HYDRODATA_URL,
    SOURCE_CH,
    TREND_RATE,
    WATER_LEVEL,
)
from .country import CountryProvider, CountryStationCoordinator, Found, SharedFetch
from .existenz_api import MEASURES, ExistenzApi

FOEN_ATTRIBUTION = "Source: Federal Office for the Environment FOEN (BAFU), via Existenz."
SENSOR_KEYS = tuple(dict.fromkeys(key for key, _ in MEASURES.values()))


class SwitzerlandCoordinator(CountryStationCoordinator):
    """Coordinator for one Swiss station's level, discharge and water quality."""

    source = SOURCE_CH
    manufacturer = "Federal Office for the Environment FOEN"
    attribution = FOEN_ATTRIBUTION
    # Heights are metres above sea level, up to the highest lakes
    threshold_limits = (0.0, 2500.0)
    # A station can have only a discharge
    reading_keys = (WATER_LEVEL, "discharge")
    provider: SwitzerlandProvider

    @property
    def configuration_url(self) -> str | None:
        return FOEN_HYDRODATA_URL

    async def _async_update_data(self) -> dict[str, Any]:
        self.sensor_attrs = {}
        mine: dict[str, Reading] = (await self.provider.latest.get()).get(self.station, {})
        data: dict[str, Any] = {
            key: self._keep_reading(key, mine.get(key))
            for key in SENSOR_KEYS
            if key in self.available_sensors
        }
        if self.last_reading_time is None:
            raise self.no_reading()
        # Existenz gives only the newest value, so the trend comes from those seen
        data[TREND_RATE] = self.trend_from_seen(self._readings.get(WATER_LEVEL))
        return data


class SwitzerlandProvider(CountryProvider):
    """Switzerland, from the FOEN's data. One request serves every station."""

    source = SOURCE_CH
    country_name = "Switzerland"
    country_code = "CH"
    publisher = "Federal Office for the Environment FOEN"
    attribution = FOEN_ATTRIBUTION
    licence = "FOEN terms of use"
    bounds = (45.8, 5.9, 47.9, 10.6)
    coordinator_class = SwitzerlandCoordinator

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.api = ExistenzApi(async_get_clientsession(hass))
        self.latest: SharedFetch[dict[str, dict[str, Reading]]] = SharedFetch(self.api.latest, {})

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        return [
            Found(
                SOURCE_CH,
                s["station"],
                s["name"],
                s["latitude"],
                s["longitude"],
                s["water_body"],
                data=s,
            )
            for s in await self.api.stations()
        ]

    async def async_subentry_data(self, found: Found) -> dict[str, Any]:
        sensors = await self.api.sensors(found.ref, dt_util.utcnow())
        details = {
            key: value
            for key, value in (
                ("water_body", found.river),
                ("water_body_type", found.data.get("water_body_type", "")),
            )
            if value
        }
        return {
            CONF_STATION: found.ref,
            CONF_STATION_NAME: found.name,
            CONF_AVAILABLE_SENSORS: sensors,
            CONF_LATITUDE: found.latitude,
            CONF_LONGITUDE: found.longitude,
            CONF_STATION_INFO: {"details": details},
        }
