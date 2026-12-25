"""Luxembourg: stations read from the Administration de la gestion de l'eau's open data."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from ...api import Reading
from ...const import (
    CONF_AGE_NAME,
    CONF_AVAILABLE_SENSORS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_STATION,
    CONF_STATION_NAME,
    SOURCE_LU,
    TREND_RATE,
    WATER_LEVEL,
)
from ...coordinator import trend_rate
from ...country import CountryProvider, CountryStationCoordinator, Found, SharedFetch
from .api import AgeApi


class LuxembourgCoordinator(CountryStationCoordinator):
    """Coordinator for one Luxembourg station's Water Level."""

    source = SOURCE_LU
    manufacturer = "Administration de la gestion de l'eau"
    # Gauge readings run from about -5 m to +10 m on a station's own zero
    threshold_limits = (-50.0, 100.0)
    provider: LuxembourgProvider

    async def _async_update_data(self) -> dict[str, Any]:
        self.sensor_attrs = {}
        readings = (await self.provider.levels.get()).get(self.entry_data[CONF_AGE_NAME], [])
        data: dict[str, Any] = {
            WATER_LEVEL: self._keep_reading(WATER_LEVEL, readings[-1] if readings else None)
        }
        if self.last_reading_time is None:
            raise self.no_reading()
        data[TREND_RATE] = trend_rate(readings)
        return data


class LuxembourgProvider(CountryProvider):
    bounds = (49.4, 5.7, 50.2, 6.6)
    """Luxembourg, from the AGE's levels file. One download serves every station."""

    source = SOURCE_LU
    country_name = "Luxembourg"
    country_code = "LU"
    publisher = "Administration de la gestion de l'eau"
    attribution = "Source: Administration de la gestion de l'eau, Luxembourg (data.public.lu)."
    licence = "CC0"
    coordinator_class = LuxembourgCoordinator

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.api = AgeApi(async_get_clientsession(hass))
        self.levels: SharedFetch[dict[str, list[Reading]]] = SharedFetch(self.api.levels, {})

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        return [
            Found(
                SOURCE_LU,
                s["station"],
                s["name"],
                s["latitude"],
                s["longitude"],
                data=s,
            )
            for s in await self.api.stations()
        ]

    async def async_subentry_data(self, found: Found) -> dict[str, Any]:
        age_name = found.data["age_name"]
        await self.api.check(age_name, dt_util.utcnow())
        return {
            CONF_STATION: found.ref,
            CONF_STATION_NAME: found.name,
            CONF_AGE_NAME: age_name,
            CONF_AVAILABLE_SENSORS: [WATER_LEVEL],
            CONF_LATITUDE: found.latitude,
            CONF_LONGITUDE: found.longitude,
        }
