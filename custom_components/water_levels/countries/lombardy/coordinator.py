"""Lombardy: stations read from ARPA Lombardia's hydrometric sensors."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from ...api import Reading
from ...const import (
    ARPAL_WEB_URL,
    CONF_AVAILABLE_SENSORS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_SERIES,
    CONF_STATION,
    CONF_STATION_INFO,
    CONF_STATION_NAME,
    SOURCE_LB,
    TREND_RATE,
    WATER_LEVEL,
)
from ...coordinator import trend_rate
from ...country import CountryProvider, CountryStationCoordinator, Found, SharedFetch
from .api import ArpalApi

ARPAL_ATTRIBUTION = "Source: ARPA Lombardia, Regione Lombardia (dati.lombardia.it)."


class LombardyCoordinator(CountryStationCoordinator):
    """Coordinator for one Lombard station's level and discharge."""

    source = SOURCE_LB
    manufacturer = "ARPA Lombardia"
    attribution = ARPAL_ATTRIBUTION
    # Levels are metres on the gauge's own zero
    threshold_limits = (-5.0, 20.0)
    # A station can have only a discharge
    reading_keys = (WATER_LEVEL, "discharge")
    provider: LombardyProvider

    @property
    def configuration_url(self) -> str | None:
        return ARPAL_WEB_URL

    async def _async_update_data(self) -> dict[str, Any]:
        self.sensor_attrs = {}
        recent = await self.provider.latest.get()
        series: dict[str, str] = self.entry_data.get(CONF_SERIES, {})
        data: dict[str, Any] = {}
        for key, sensor in series.items():
            if key in self.available_sensors:
                readings: list[Reading] = recent.get(sensor, [])
                data[key] = self._keep_reading(key, readings[-1] if readings else None)
        if self.last_reading_time is None:
            raise self.no_reading()
        data[TREND_RATE] = trend_rate(recent.get(series.get(WATER_LEVEL, ""), []))
        return data


class LombardyProvider(CountryProvider):
    """Lombardy, from ARPA Lombardia's open data. One request serves every station."""

    source = SOURCE_LB
    country_name = "Lombardy"
    country_code = "IT"
    publisher = "ARPA Lombardia"
    attribution = ARPAL_ATTRIBUTION
    licence = "Creative Commons CC0 1.0"
    bounds = (44.6, 8.4, 46.7, 11.5)
    coordinator_class = LombardyCoordinator

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass)
        self.api = ArpalApi(async_get_clientsession(hass))
        self.latest: SharedFetch[dict[str, list[Reading]]] = SharedFetch(self.api.latest, {})

    async def async_search(self, latitude: float, longitude: float, radius: float) -> list[Found]:
        return [
            Found(SOURCE_LB, s["station"], s["name"], s["latitude"], s["longitude"], data=s)
            for s in await self.api.stations()
        ]

    async def async_subentry_data(self, found: Found) -> dict[str, Any]:
        sensors = await self.api.check(found.data, dt_util.utcnow())
        details: dict[str, Any] = {
            key: value
            for key, value in (
                ("province", found.data["province"]),
                ("station_elevation_m", found.data["elevation"]),
            )
            if value not in ("", None)
        }
        return {
            CONF_STATION: found.ref,
            CONF_STATION_NAME: found.name,
            CONF_AVAILABLE_SENSORS: sensors,
            CONF_SERIES: found.data["series"],
            CONF_LATITUDE: found.latitude,
            CONF_LONGITUDE: found.longitude,
            CONF_STATION_INFO: {"details": details},
        }
